"""Build a Tableau Public 2026.3 workbook for the card-payments and fraud monitor."""

from __future__ import annotations

import hashlib
import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperProcess,
    Inserter,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)

ROOT = Path(__file__).resolve().parents[1]
TABLEAU_DATA = ROOT / "data" / "tableau"
OUT = ROOT / "tableau"
DATA_DIR = OUT / "packaged-data"
EXTRACT_DIR = DATA_DIR / "Extracts"

EURO = 'c&quot;€&quot;#,##0'
PERCENT = "p0.0%"
RATE = "p0.000%"


def object_id(filename: str) -> str:
    digest = hashlib.md5(filename.encode("utf-8")).hexdigest().upper()
    return f"{filename}_{digest}"


def prepare_csvs() -> dict[str, pd.DataFrame]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

    monthly = pd.read_csv(TABLEAU_DATA / "monthly_headline.csv")
    monthly = monthly[monthly["month_label"] >= "2024-01"].copy()
    spend_rows = []
    channel_rows = []
    for row in monthly.itertuples(index=False):
        spend_rows.append(
            {"month_label": row.month_label, "series": "Household card spend", "spend_eur": float(row.card_spend_eur)}
        )
        channel_rows.extend(
            [
                {"month_label": row.month_label, "series": "Domestic online", "spend_eur": float(row.domestic_online_eur)},
                {"month_label": row.month_label, "series": "Domestic POS", "spend_eur": float(row.domestic_pos_eur)},
                {"month_label": row.month_label, "series": "Overseas", "spend_eur": float(row.overseas_spend_eur)},
            ]
        )

    sectors = pd.read_csv(TABLEAU_DATA / "merchant_sector_latest.csv")[["merchant_name", "spend_eur"]].copy()
    sectors = sectors.sort_values("spend_eur", ascending=False)

    subsectors = pd.read_csv(TABLEAU_DATA / "merchant_subsector_latest.csv")
    subsectors = subsectors.sort_values("spend_eur", ascending=False).head(10)[["merchant_name", "spend_eur"]].copy()

    counties = pd.read_csv(TABLEAU_DATA / "county_contactless_latest.csv")
    counties = counties.sort_values("spend_eur", ascending=False).head(10).copy()
    county_spend = counties[["county_name", "spend_eur"]].copy()
    county_contactless = counties[["county_name", "contactless_share"]].copy()

    fraud_rate = pd.read_csv(TABLEAU_DATA / "card_fraud_rate_annual.csv")
    fraud_rate["report_year"] = fraud_rate["report_year"].astype(str)
    fraud_value = fraud_rate[["report_year", "fraud_eur"]].copy()
    fraud_rate_chart = fraud_rate[["report_year", "fraud_rate"]].copy()

    fraud_types = pd.read_csv(TABLEAU_DATA / "payment_fraud_published_latest.csv")
    fraud_types["transaction_type"] = fraud_types["transaction_type"].replace(
        {"Cash withdrawals using cards": "Cash withdrawals"}
    )
    fraud_types = fraud_types.sort_values("fraud_eur", ascending=False)

    channel = pd.read_csv(TABLEAU_DATA / "card_fraud_channel_annual.csv")
    channel = channel[(channel["fraud_type"] == "Fraud") & (channel["unit_measure"] == "EUR")][
        ["report_year", "remote_channel", "observation"]
    ].copy()
    channel["report_year"] = channel["report_year"].astype(str)
    channel = channel.rename(columns={"observation": "fraud_eur"})

    sca = pd.read_csv(TABLEAU_DATA / "card_fraud_sca_channel_latest.csv")
    sca = sca[sca["unit_measure"] == "EUR"][["remote_channel", "sca_status", "observation"]].copy()
    sca = sca.rename(columns={"observation": "fraud_eur"})

    function = pd.read_csv(TABLEAU_DATA / "card_fraud_function_latest.csv")
    function = function[function["unit_measure"] == "EUR"][["remote_channel", "card_function", "observation"]].copy()
    function = function.rename(columns={"observation": "fraud_eur"})

    frames = {
        "spend_trend.csv": pd.DataFrame(spend_rows),
        "channel_trend.csv": pd.DataFrame(channel_rows),
        "sectors.csv": sectors,
        "subsectors.csv": subsectors,
        "counties.csv": county_spend,
        "contactless.csv": county_contactless,
        "fraud_value.csv": fraud_value,
        "fraud_rate.csv": fraud_rate_chart,
        "fraud_types.csv": fraud_types,
        "fraud_channel.csv": channel,
        "fraud_sca.csv": sca,
        "fraud_function.csv": function,
    }
    for name, frame in frames.items():
        frame.to_csv(DATA_DIR / name, index=False)
    return frames


def sql_type(datatype: str) -> SqlType:
    if datatype == "integer":
        return SqlType.big_int()
    if datatype == "real":
        return SqlType.double()
    return SqlType.text()


def write_hyper(frame: pd.DataFrame, columns: list[tuple], hyper_path: Path) -> None:
    if hyper_path.exists():
        hyper_path.unlink()
    table = TableName("Extract", "Extract")
    definition = TableDefinition(
        table,
        [TableDefinition.Column(name, sql_type(datatype)) for name, datatype, *_ in columns],
    )
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
        with Connection(hyper.endpoint, str(hyper_path), CreateMode.CREATE_AND_REPLACE) as connection:
            connection.catalog.create_schema("Extract")
            connection.catalog.create_table(definition)
            with Inserter(connection, definition) as inserter:
                for row in frame.itertuples(index=False, name=None):
                    values = []
                    for value, (name, datatype, *_rest) in zip(row, columns):
                        if pd.isna(value):
                            values.append(None)
                        elif datatype == "integer":
                            values.append(int(value))
                        elif datatype == "real":
                            values.append(float(value))
                        else:
                            values.append(str(value))
                    inserter.add_row(values)
                inserter.execute()


def relation_columns(columns: list[tuple]) -> str:
    return "\n".join(
        f"            <column datatype='{datatype}' name='{name}' ordinal='{ordinal}' />"
        for ordinal, (name, datatype, *_rest) in enumerate(columns)
    )


def metadata_column(
    parent: str,
    oid: str,
    name: str,
    ordinal: int,
    datatype: str,
    remote_type: int,
    aggregation: str,
    family: str | None = None,
    approx_count: int | None = None,
) -> str:
    extra = ""
    if datatype == "string":
        extra = """
            <scale>1</scale>
            <width>1073741823</width>
            <contains-null>true</contains-null>
            <collation flag='0' name='LEN_RGB' />"""
    else:
        extra = """
            <contains-null>true</contains-null>"""
    family_xml = f"\n            <family>{family}</family>" if family else ""
    approx_xml = f"\n            <approx-count>{approx_count}</approx-count>" if approx_count is not None else ""
    return f"""          <metadata-record class='column'>
            <remote-name>{name}</remote-name>
            <remote-type>{remote_type}</remote-type>
            <local-name>[{name}]</local-name>
            <parent-name>[{parent}]</parent-name>
            <remote-alias>{name}</remote-alias>
            <ordinal>{ordinal}</ordinal>{family_xml}
            <local-type>{datatype}</local-type>
            <aggregation>{aggregation}</aggregation>{approx_xml}{extra}
            <object-id>[{oid}]</object-id>
          </metadata-record>"""


def datasource_xml(
    caption: str,
    ds_name: str,
    connection_name: str,
    filename: str,
    columns: list[tuple],
    frame: pd.DataFrame,
) -> str:
    oid = object_id(filename)
    table = f"[{Path(filename).stem}#csv]"
    cols = relation_columns(columns)
    live_metadata = "\n".join(
        metadata_column(filename, oid, name, ordinal, datatype, remote, agg)
        for ordinal, (name, datatype, remote, agg, _role, _type, *_fmt) in enumerate(columns)
    )
    extract_metadata = "\n".join(
        metadata_column(
            "Extract",
            oid,
            name,
            ordinal,
            datatype,
            remote,
            agg,
            family=filename,
            approx_count=int(frame[name].nunique(dropna=True)),
        )
        for ordinal, (name, datatype, remote, agg, _role, _type, *_fmt) in enumerate(columns)
    )
    field_cols = []
    for name, datatype, _remote, _agg, role, field_type, *fmt in columns:
        format_xml = f" default-format='{fmt[0]}'" if fmt else ""
        field_cols.append(
            f"      <column caption='{name.replace('_', ' ').title()}' datatype='{datatype}'{format_xml} name='[{name}]' role='{role}' type='{field_type}' />"
        )
    hyper_name = f"{Path(filename).stem}.hyper"
    updated = datetime.now().strftime("%m/%d/%Y %I:%M:%S %p")
    return f"""    <datasource caption='{caption}' inline='true' name='{ds_name}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption='{caption}' name='{connection_name}'>
            <connection class='textscan' directory='Data' filename='{filename}' password='' server='' />
          </named-connection>
        </named-connections>
        <relation connection='{connection_name}' name='{filename}' table='{table}' type='table'>
          <columns character-set='UTF-8' header='yes' locale='en_US'>
{cols}
          </columns>
        </relation>
        <metadata-records>
          <metadata-record class='capability'>
            <remote-name />
            <remote-type>0</remote-type>
            <parent-name>[{filename}]</parent-name>
            <remote-alias />
            <aggregation>Count</aggregation>
            <contains-null>true</contains-null>
            <attributes>
              <attribute datatype='string' name='character-set'>&quot;UTF-8&quot;</attribute>
              <attribute datatype='string' name='collation'>&quot;en_US&quot;</attribute>
              <attribute datatype='string' name='field-delimiter'>&quot;,&quot;</attribute>
              <attribute datatype='string' name='header-row'>&quot;true&quot;</attribute>
              <attribute datatype='string' name='locale'>&quot;en_US&quot;</attribute>
              <attribute datatype='string' name='single-char'>&quot;&quot;</attribute>
            </attributes>
          </metadata-record>
{live_metadata}
        </metadata-records>
      </connection>
      <aliases enabled='yes' />
      <column caption='{filename}' datatype='table' name='[__tableau_internal_object_id__].[{oid}]' role='measure' type='quantitative' />
{chr(10).join(field_cols)}
      <extract count='-1' enabled='true' object-id='' units='records' user-specific='false'>
        <connection access_mode='readonly' author-locale='en_US' class='hyper' dbname='Data/Extracts/{hyper_name}' default-settings='hyper' schema='Extract' sslmode='' tablename='Extract' update-time='{updated}' username='tableau_internal_user'>
          <relation name='Extract' table='[Extract].[Extract]' type='table' />
          <metadata-records>
{extract_metadata}
          </metadata-records>
        </connection>
      </extract>
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
      <semantic-values>
        <semantic-value key='[Country].[Name]' value='&quot;Ireland&quot;' />
      </semantic-values>
      <object-graph>
        <objects>
          <object caption='{filename}' id='{oid}'>
            <properties context=''>
              <relation connection='{connection_name}' name='{filename}' table='{table}' type='table'>
                <columns character-set='UTF-8' header='yes' locale='en_US'>
{cols}
                </columns>
              </relation>
            </properties>
            <properties context='extract'>
              <relation name='Extract' table='[Extract].[Extract]' type='table' />
            </properties>
          </object>
        </objects>
      </object-graph>
    </datasource>"""


def worksheet_window(name: str, uuid: str) -> str:
    return f"""    <window class='worksheet' name='{name}'>
      <cards>
        <edge name='left'>
          <strip size='160'>
            <card type='pages' />
            <card type='filters' />
            <card type='marks' />
          </strip>
        </edge>
        <edge name='top'>
          <strip size='2147483647'>
            <card type='columns' />
          </strip>
          <strip size='2147483647'>
            <card type='rows' />
          </strip>
          <strip size='31'>
            <card type='title' />
          </strip>
        </edge>
      </cards>
      <simple-id uuid='{uuid}' />
    </window>"""


def dim_dep(ds: str, name: str, caption: str, field_type: str = "nominal") -> str:
    datatype = "string"
    return f"""            <column caption='{caption}' datatype='{datatype}' name='[{name}]' role='dimension' type='{field_type}' />
            <column-instance column='[{name}]' derivation='None' name='[none:{name}:nk]' pivot='key' type='nominal' />"""


def measure_dep(ds: str, name: str, caption: str, fmt: str | None = None) -> str:
    format_xml = f" default-format='{fmt}'" if fmt else ""
    return f"""            <column caption='{caption}' datatype='real'{format_xml} name='[{name}]' role='measure' type='quantitative' />
            <column-instance column='[{name}]' derivation='Sum' name='[sum:{name}:qk]' pivot='key' type='quantitative' />"""


def manual_sort(ds: str, field: str, values: list[str]) -> str:
    buckets = "\n".join(f"              <bucket>&quot;{escape(value)}&quot;</bucket>" for value in values)
    return f"""          <sort class='manual' column='[{ds}].[none:{field}:nk]' direction='ASC'>
            <dictionary>
{buckets}
            </dictionary>
          </sort>"""


def line_sheet(
    name: str,
    uuid: str,
    caption: str,
    ds: str,
    x_field: str,
    x_caption: str,
    y_field: str,
    y_caption: str,
    y_fmt: str,
    color_field: str | None = None,
    color_caption: str | None = None,
) -> str:
    color_dep = ""
    color_enc = ""
    if color_field and color_caption:
        color_dep = "\n" + dim_dep(ds, color_field, color_caption)
        color_enc = f"""
            <encodings>
              <color column='[{ds}].[none:{color_field}:nk]' />
            </encodings>"""
    return f"""    <worksheet name='{name}'>
      <table>
        <view>
          <datasources>
            <datasource caption='{caption}' name='{ds}' />
          </datasources>
          <datasource-dependencies datasource='{ds}'>
{dim_dep(ds, x_field, x_caption)}
{measure_dep(ds, y_field, y_caption, y_fmt)}{color_dep}
          </datasource-dependencies>
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Line' />{color_enc}
          </pane>
        </panes>
        <rows>[{ds}].[sum:{y_field}:qk]</rows>
        <cols>[{ds}].[none:{x_field}:nk]</cols>
      </table>
      <simple-id uuid='{uuid}' />
    </worksheet>"""


def bar_sheet(
    name: str,
    uuid: str,
    caption: str,
    ds: str,
    dim_field: str,
    dim_caption: str,
    measure_field: str,
    measure_caption: str,
    measure_fmt: str,
    sort_values: list[str] | None = None,
    color_field: str | None = None,
    color_caption: str | None = None,
) -> str:
    color_dep = ""
    color_enc = ""
    sort_xml = f"\n{manual_sort(ds, dim_field, sort_values)}" if sort_values else ""
    if color_field and color_caption:
        color_dep = "\n" + dim_dep(ds, color_field, color_caption)
        color_enc = f"""
            <encodings>
              <color column='[{ds}].[none:{color_field}:nk]' />
            </encodings>"""
    return f"""    <worksheet name='{name}'>
      <table>
        <view>
          <datasources>
            <datasource caption='{caption}' name='{ds}' />
          </datasources>
          <datasource-dependencies datasource='{ds}'>
{dim_dep(ds, dim_field, dim_caption)}
{measure_dep(ds, measure_field, measure_caption, measure_fmt)}{color_dep}
          </datasource-dependencies>{sort_xml}
          <aggregation value='true' />
        </view>
        <style />
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view>
              <breakdown value='auto' />
            </view>
            <mark class='Bar' />{color_enc}
          </pane>
        </panes>
        <rows>[{ds}].[none:{dim_field}:nk]</rows>
        <cols>[{ds}].[sum:{measure_field}:qk]</cols>
      </table>
      <simple-id uuid='{uuid}' />
    </worksheet>"""


def zone_style() -> str:
    return """              <zone-style>
                <format attr='border-color' value='#d9e2ec' />
                <format attr='border-style' value='solid' />
                <format attr='border-width' value='1' />
                <format attr='margin' value='4' />
                <format attr='background-color' value='#ffffff' />
              </zone-style>"""


def sheet_zone(zone_id: int, name: str, x: int, y: int, w: int, h: int) -> str:
    return f"""            <zone h='{h}' id='{zone_id}' name='{name}' w='{w}' x='{x}' y='{y}'>
{zone_style()}
            </zone>"""


def text_zone(zone_id: int, x: int, y: int, w: int, h: int, title: str, subtitle: str, fill: str) -> str:
    return f"""            <zone h='{h}' id='{zone_id}' type-v2='text' w='{w}' x='{x}' y='{y}'>
              <formatted-text>
                <run bold='true' fontcolor='#102a43' fontname='Tableau Semibold' fontsize='16'>{escape(title)}&#10;</run>
                <run fontcolor='#486581' fontsize='10'>{escape(subtitle)}</run>
              </formatted-text>
              <zone-style>
                <format attr='border-color' value='#d9e2ec' />
                <format attr='border-style' value='solid' />
                <format attr='border-width' value='1' />
                <format attr='margin' value='4' />
                <format attr='background-color' value='{fill}' />
              </zone-style>
            </zone>"""


def header_zone(zone_id: int, title: str, subtitle: str) -> str:
    return f"""            <zone h='5200' id='{zone_id}' type-v2='text' w='98400' x='800' y='600'>
              <formatted-text>
                <run bold='true' fontcolor='#102a43' fontname='Tableau Semibold' fontsize='18'>{escape(title)}&#10;</run>
                <run fontcolor='#486581' fontsize='10'>{escape(subtitle)}</run>
              </formatted-text>
            </zone>"""


def workbook_xml(frames: dict[str, pd.DataFrame], specs: dict[str, list[tuple]]) -> str:
    sources = [
        ("Household card spend", "federated.spendtrend01", "textscan.spend", "spend_trend.csv"),
        ("Domestic and overseas channels", "federated.channeltr01", "textscan.channel", "channel_trend.csv"),
        ("Merchant sectors", "federated.sectors0001", "textscan.sectors", "sectors.csv"),
        ("Merchant subsectors", "federated.subsect0001", "textscan.subsectors", "subsectors.csv"),
        ("County card spend", "federated.counties001", "textscan.counties", "counties.csv"),
        ("County contactless share", "federated.contactl001", "textscan.contactless", "contactless.csv"),
        ("Card fraud value", "federated.fraudval001", "textscan.fraudvalue", "fraud_value.csv"),
        ("Card fraud rate", "federated.fraudrat001", "textscan.fraudrate", "fraud_rate.csv"),
        ("Published payment fraud", "federated.fraudtyp001", "textscan.fraudtypes", "fraud_types.csv"),
        ("Domestic card fraud channel", "federated.fraudchn001", "textscan.fraudchannel", "fraud_channel.csv"),
        ("Domestic card fraud SCA", "federated.fraudsca001", "textscan.fraudsca", "fraud_sca.csv"),
        ("Domestic card fraud function", "federated.fraudfn0001", "textscan.fraudfunction", "fraud_function.csv"),
    ]
    datasources = "\n".join(
        datasource_xml(caption, ds_name, connection, filename, specs[filename], frames[filename])
        for caption, ds_name, connection, filename in sources
    )

    spend_ds = "federated.spendtrend01"
    channel_ds = "federated.channeltr01"
    sector_ds = "federated.sectors0001"
    sub_ds = "federated.subsect0001"
    county_ds = "federated.counties001"
    contact_ds = "federated.contactl001"
    fraud_value_ds = "federated.fraudval001"
    fraud_rate_ds = "federated.fraudrat001"
    fraud_type_ds = "federated.fraudtyp001"
    fraud_channel_ds = "federated.fraudchn001"
    fraud_sca_ds = "federated.fraudsca001"
    fraud_fn_ds = "federated.fraudfn0001"

    worksheets = "\n".join(
        [
            line_sheet(
                "Household card spend",
                "{11111111-1111-1111-1111-111111111111}",
                "Household card spend",
                spend_ds,
                "month_label",
                "Month",
                "spend_eur",
                "Spend",
                EURO,
            ),
            line_sheet(
                "Online, POS and overseas spend",
                "{11111111-1111-1111-1111-111111111112}",
                "Domestic and overseas channels",
                channel_ds,
                "month_label",
                "Month",
                "spend_eur",
                "Spend",
                EURO,
                "series",
                "Channel",
            ),
            bar_sheet(
                "Spend by sector",
                "{11111111-1111-1111-1111-111111111113}",
                "Merchant sectors",
                sector_ds,
                "merchant_name",
                "Sector",
                "spend_eur",
                "Spend",
                EURO,
                frames["sectors.csv"]["merchant_name"].tolist(),
            ),
            bar_sheet(
                "Largest merchant categories",
                "{11111111-1111-1111-1111-111111111114}",
                "Merchant subsectors",
                sub_ds,
                "merchant_name",
                "Category",
                "spend_eur",
                "Spend",
                EURO,
                frames["subsectors.csv"]["merchant_name"].tolist(),
            ),
            bar_sheet(
                "Card spend by county",
                "{11111111-1111-1111-1111-111111111115}",
                "County card spend",
                county_ds,
                "county_name",
                "County",
                "spend_eur",
                "Spend",
                EURO,
                frames["counties.csv"]["county_name"].tolist(),
            ),
            bar_sheet(
                "Contactless share by county",
                "{11111111-1111-1111-1111-111111111116}",
                "County contactless share",
                contact_ds,
                "county_name",
                "County",
                "contactless_share",
                "Contactless share",
                PERCENT,
                frames["contactless.csv"].sort_values("contactless_share", ascending=False)["county_name"].tolist(),
            ),
            bar_sheet(
                "Card fraud value by year",
                "{22222222-2222-2222-2222-222222222221}",
                "Card fraud value",
                fraud_value_ds,
                "report_year",
                "Year",
                "fraud_eur",
                "Fraud value",
                EURO,
                ["2022", "2023", "2024", "2025"],
            ),
            line_sheet(
                "Card fraud rate by year",
                "{22222222-2222-2222-2222-222222222222}",
                "Card fraud rate",
                fraud_rate_ds,
                "report_year",
                "Year",
                "fraud_rate",
                "Fraud rate",
                RATE,
            ),
            bar_sheet(
                "Published fraud by payment type",
                "{22222222-2222-2222-2222-222222222223}",
                "Published payment fraud",
                fraud_type_ds,
                "transaction_type",
                "Payment type",
                "fraud_eur",
                "Fraud value",
                EURO,
                frames["fraud_types.csv"]["transaction_type"].tolist(),
            ),
            line_sheet(
                "Domestic online and POS fraud",
                "{22222222-2222-2222-2222-222222222224}",
                "Domestic card fraud channel",
                fraud_channel_ds,
                "report_year",
                "Year",
                "fraud_eur",
                "Fraud value",
                EURO,
                "remote_channel",
                "Channel",
            ),
            bar_sheet(
                "SCA and non-SCA card fraud",
                "{22222222-2222-2222-2222-222222222225}",
                "Domestic card fraud SCA",
                fraud_sca_ds,
                "remote_channel",
                "Channel",
                "fraud_eur",
                "Fraud value",
                EURO,
                ["Online", "POS"],
                "sca_status",
                "Authentication",
            ),
            bar_sheet(
                "Debit and credit card fraud",
                "{22222222-2222-2222-2222-222222222226}",
                "Domestic card fraud function",
                fraud_fn_ds,
                "remote_channel",
                "Channel",
                "fraud_eur",
                "Fraud value",
                EURO,
                ["Online", "POS"],
                "card_function",
                "Card type",
            ),
        ]
    )

    spending_dashboard = f"""    <dashboard enable-sort-zone-taborder='true' name='Ireland Household Card Spending'>
      <style />
      <size maxheight='1000' maxwidth='1600' minheight='1000' minwidth='1600' />
      <zones>
        <zone h='100000' id='4' type-v2='layout-basic' w='100000' x='0' y='0'>
{header_zone(10, "Ireland Household Card Spending", "Central Bank of Ireland. Personal cards issued to Irish households. October 2026.")}
{text_zone(11, 800, 6200, 24600, 9000, "€9.54bn", "October 2026 card spend", "#e6f0f7")}
{text_zone(12, 25400, 6200, 24600, 9000, "-3.19%", "Spend versus October 2025", "#f7efe6")}
{text_zone(13, 50000, 6200, 24600, 9000, "€1.88bn", "Groceries and perishables", "#e8f5ef")}
{text_zone(14, 74600, 6200, 24600, 9000, "-37.3%", "Domestic financial-services spend", "#f8eaea")}
{sheet_zone(21, "Household card spend", 800, 16000, 49200, 27000)}
{sheet_zone(22, "Online, POS and overseas spend", 50000, 16000, 49200, 27000)}
{sheet_zone(23, "Spend by sector", 800, 43600, 32800, 27000)}
{sheet_zone(24, "Largest merchant categories", 33600, 43600, 32800, 27000)}
{sheet_zone(25, "Card spend by county", 66400, 43600, 32800, 27000)}
{sheet_zone(26, "Contactless share by county", 800, 71200, 98400, 27000)}
          <zone-style>
            <format attr='border-color' value='#000000' />
            <format attr='border-style' value='none' />
            <format attr='border-width' value='0' />
            <format attr='margin' value='8' />
            <format attr='background-color' value='#f4f7fb' />
          </zone-style>
        </zone>
      </zones>
      <simple-id uuid='{{55555555-5555-5555-5555-555555555551}}' />
    </dashboard>"""

    fraud_dashboard = f"""    <dashboard enable-sort-zone-taborder='true' name='Ireland Payment Fraud Monitor'>
      <style />
      <size maxheight='1000' maxwidth='1600' minheight='1000' minwidth='1600' />
      <zones>
        <zone h='100000' id='4' type-v2='layout-basic' w='100000' x='0' y='0'>
{header_zone(10, "Ireland Payment Fraud Monitor", "Central Bank of Ireland. Irish resident payment service providers. 2025.")}
{text_zone(11, 800, 6200, 24600, 9000, "€51.01m", "Card payment fraud in 2025", "#f8eaea")}
{text_zone(12, 25400, 6200, 24600, 9000, "0.027%", "Card fraud rate by value", "#e6f0f7")}
{text_zone(13, 50000, 6200, 24600, 9000, "€83.34m", "Credit-transfer fraud in 2025", "#f7efe6")}
{text_zone(14, 74600, 6200, 24600, 9000, "429k", "Fraudulent card payments", "#e8f5ef")}
{sheet_zone(21, "Card fraud value by year", 800, 16000, 49200, 27000)}
{sheet_zone(22, "Card fraud rate by year", 50000, 16000, 49200, 27000)}
{sheet_zone(23, "Published fraud by payment type", 800, 43600, 49200, 27000)}
{sheet_zone(24, "Domestic online and POS fraud", 50000, 43600, 49200, 27000)}
{sheet_zone(25, "SCA and non-SCA card fraud", 800, 71200, 49200, 27000)}
{sheet_zone(26, "Debit and credit card fraud", 50000, 71200, 49200, 27000)}
          <zone-style>
            <format attr='border-color' value='#000000' />
            <format attr='border-style' value='none' />
            <format attr='border-width' value='0' />
            <format attr='margin' value='8' />
            <format attr='background-color' value='#f4f7fb' />
          </zone-style>
        </zone>
      </zones>
      <simple-id uuid='{{55555555-5555-5555-5555-555555555552}}' />
    </dashboard>"""

    windows = "\n".join(
        [
            worksheet_window("Household card spend", "{66666666-6666-6666-6666-666666666661}"),
            worksheet_window("Online, POS and overseas spend", "{66666666-6666-6666-6666-666666666662}"),
            worksheet_window("Spend by sector", "{66666666-6666-6666-6666-666666666663}"),
            worksheet_window("Largest merchant categories", "{66666666-6666-6666-6666-666666666664}"),
            worksheet_window("Card spend by county", "{66666666-6666-6666-6666-666666666665}"),
            worksheet_window("Contactless share by county", "{66666666-6666-6666-6666-666666666666}"),
            worksheet_window("Card fraud value by year", "{77777777-7777-7777-7777-777777777771}"),
            worksheet_window("Card fraud rate by year", "{77777777-7777-7777-7777-777777777772}"),
            worksheet_window("Published fraud by payment type", "{77777777-7777-7777-7777-777777777773}"),
            worksheet_window("Domestic online and POS fraud", "{77777777-7777-7777-7777-777777777774}"),
            worksheet_window("SCA and non-SCA card fraud", "{77777777-7777-7777-7777-777777777775}"),
            worksheet_window("Debit and credit card fraud", "{77777777-7777-7777-7777-777777777776}"),
        ]
    )

    return f"""<?xml version='1.0' encoding='utf-8' ?>

<!-- build 20263.26.1214.1327                               -->
<workbook original-version='18.1' source-build='2026.3.3 (20263.26.1214.1327)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <AccessibleZoneTabOrder />
    <AnimationOnByDefault />
    <MarkAnimation />
    <ObjectModelEncapsulateLegacy />
    <ObjectModelExtractV2 />
    <ObjectModelTableType />
    <SchemaViewerObjectModel />
    <SheetIdentifierTracking />
    <VConnDownstreamExtractsWithWarnings />
    <WindowsPersistSimpleIdentifiers />
  </document-format-change-manifest>
  <preferences>
    <preference name='ui.encoding.shelf.height' value='24' />
    <preference name='ui.shelf.height' value='26' />
  </preferences>
  <datasources>
{datasources}
  </datasources>
  <worksheets>
{worksheets}
  </worksheets>
  <dashboards>
{spending_dashboard}
{fraud_dashboard}
  </dashboards>
  <windows source-height='30'>
{windows}
    <window class='dashboard' maximized='true' name='Ireland Household Card Spending'>
      <viewpoints>
        <viewpoint name='Household card spend' />
        <viewpoint name='Online, POS and overseas spend' />
        <viewpoint name='Spend by sector' />
        <viewpoint name='Largest merchant categories' />
        <viewpoint name='Card spend by county' />
        <viewpoint name='Contactless share by county' />
      </viewpoints>
      <active id='21' />
      <simple-id uuid='{{AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAA1}}' />
    </window>
    <window class='dashboard' name='Ireland Payment Fraud Monitor'>
      <viewpoints>
        <viewpoint name='Card fraud value by year' />
        <viewpoint name='Card fraud rate by year' />
        <viewpoint name='Published fraud by payment type' />
        <viewpoint name='Domestic online and POS fraud' />
        <viewpoint name='SCA and non-SCA card fraud' />
        <viewpoint name='Debit and credit card fraud' />
      </viewpoints>
      <active id='21' />
      <simple-id uuid='{{AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAA2}}' />
    </window>
  </windows>
</workbook>
"""


def main() -> None:
    specs = {
        "spend_trend.csv": [
            ("month_label", "string", 129, "Count", "dimension", "nominal"),
            ("series", "string", 129, "Count", "dimension", "nominal"),
            ("spend_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "channel_trend.csv": [
            ("month_label", "string", 129, "Count", "dimension", "nominal"),
            ("series", "string", 129, "Count", "dimension", "nominal"),
            ("spend_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "sectors.csv": [
            ("merchant_name", "string", 129, "Count", "dimension", "nominal"),
            ("spend_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "subsectors.csv": [
            ("merchant_name", "string", 129, "Count", "dimension", "nominal"),
            ("spend_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "counties.csv": [
            ("county_name", "string", 129, "Count", "dimension", "nominal"),
            ("spend_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "contactless.csv": [
            ("county_name", "string", 129, "Count", "dimension", "nominal"),
            ("contactless_share", "real", 5, "Avg", "measure", "quantitative", PERCENT),
        ],
        "fraud_value.csv": [
            ("report_year", "string", 129, "Count", "dimension", "nominal"),
            ("fraud_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "fraud_rate.csv": [
            ("report_year", "string", 129, "Count", "dimension", "nominal"),
            ("fraud_rate", "real", 5, "Avg", "measure", "quantitative", RATE),
        ],
        "fraud_types.csv": [
            ("transaction_type", "string", 129, "Count", "dimension", "nominal"),
            ("fraud_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "fraud_channel.csv": [
            ("report_year", "string", 129, "Count", "dimension", "nominal"),
            ("remote_channel", "string", 129, "Count", "dimension", "nominal"),
            ("fraud_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "fraud_sca.csv": [
            ("remote_channel", "string", 129, "Count", "dimension", "nominal"),
            ("sca_status", "string", 129, "Count", "dimension", "nominal"),
            ("fraud_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
        "fraud_function.csv": [
            ("remote_channel", "string", 129, "Count", "dimension", "nominal"),
            ("card_function", "string", 129, "Count", "dimension", "nominal"),
            ("fraud_eur", "real", 5, "Sum", "measure", "quantitative", EURO),
        ],
    }
    frames = prepare_csvs()
    for filename, columns in specs.items():
        write_hyper(frames[filename], columns, EXTRACT_DIR / f"{Path(filename).stem}.hyper")

    twb_path = OUT / "Ireland Card Payments and Fraud Monitor.twb"
    twbx_path = OUT / "Ireland Card Payments and Fraud Monitor.twbx"
    OUT.mkdir(parents=True, exist_ok=True)
    twb_path.write_text(workbook_xml(frames, specs), encoding="utf-8")
    if twbx_path.exists():
        twbx_path.unlink()
    with zipfile.ZipFile(twbx_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(twb_path, twb_path.name)
        for csv_path in sorted(DATA_DIR.glob("*.csv")):
            archive.write(csv_path, f"Data/{csv_path.name}")
        for hyper_path in sorted(EXTRACT_DIR.glob("*.hyper")):
            archive.write(hyper_path, f"Data/Extracts/{hyper_path.name}")
    print(twbx_path)


if __name__ == "__main__":
    main()
