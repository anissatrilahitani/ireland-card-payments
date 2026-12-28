"""Download Central Bank of Ireland card-payment and fraud files."""

from __future__ import annotations

import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

FILES = {
    "mpci_data.csv": "https://opendata.centralbank.ie/dataset/19af4a3e-ed9f-41ee-ad9b-52dc72354a15/resource/09fb7335-f89f-4c47-89be-5e4156a61a37/download/mpci_data.csv",
    "mpcp_cardpayments.csv": "https://opendata.centralbank.ie/dataset/19af4a3e-ed9f-41ee-ad9b-52dc72354a15/resource/48aca6f9-bfd2-40fd-b746-e93c0ee32e41/download/mpcp_cardpayments.csv",
    "mpcy_cardpaymentsbycounty.csv": "https://opendata.centralbank.ie/dataset/19af4a3e-ed9f-41ee-ad9b-52dc72354a15/resource/5503f6fb-b83b-472d-b755-694f4daf4a58/download/mpcy_cardpaymentsbycounty.csv",
    "mpmc_cardpaymentsbymerchantcategory.csv": "https://opendata.centralbank.ie/dataset/19af4a3e-ed9f-41ee-ad9b-52dc72354a15/resource/6ecf9975-8bc9-4872-a62c-7916a7f8988f/download/mpmc_cardpaymentsbymerchantcategory.csv",
    "hpay_powerbi.csv": "https://opendata.centralbank.ie/dataset/58cd6e31-de01-430e-b6d2-667d10d52713/resource/62fb2fb0-92ba-4aa5-b767-7a4645119a29/download/hpay_powerbi.csv",
    "hpcp_2022_12_31.csv": "https://opendata.centralbank.ie/dataset/58cd6e31-de01-430e-b6d2-667d10d52713/resource/95869ac1-61ba-469e-ae97-f045b6f16f22/download/hpcp_2022_12_31.csv",
    "hpcp_2023_12_31.csv": "https://opendata.centralbank.ie/dataset/58cd6e31-de01-430e-b6d2-667d10d52713/resource/12b0ba3a-4cab-41d2-89b7-efe000a9d4b2/download/hpcp_2023_12_31.csv",
    "hpcp_2024_12_31.csv": "https://opendata.centralbank.ie/dataset/58cd6e31-de01-430e-b6d2-667d10d52713/resource/d6e5e128-b421-42fe-b68f-2fdee77016ad/download/hpcp_2024_12_31.csv",
    "hpcp_2025_12_31.csv": "https://opendata.centralbank.ie/dataset/58cd6e31-de01-430e-b6d2-667d10d52713/resource/5033aec7-5549-492d-a73f-27e75b53f908/download/hpcp_2025_12_31.csv",
}


def download(url: str, dest: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        dest.write_bytes(response.read())


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        dest = RAW / name
        if dest.exists() and dest.stat().st_size > 0:
            print(f"exists {name}")
            continue
        print(f"download {name}")
        download(url, dest)
        time.sleep(0.3)
    print("done")


if __name__ == "__main__":
    main()
