"""
Batch Email Invoice Sender
- Kirim 1 email per file PDF ke alamat yang sama.
- Dukungan template HTML sederhana.
- Mode simulasi (dry-run) untuk uji tanpa kirim email.

Catatan:
- Untuk Gmail, gunakan App Password (bukan password biasa).
- Set kredensial via environment variables.
"""

from __future__ import annotations

import os
import mimetypes
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List
import smtplib
from email.message import EmailMessage
from email.utils import make_msgid
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


@dataclass
class EmailConfig:
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_pass: str
    use_tls: bool
    sender: str
    recipient: str
    subject_template: str
    dry_run: bool


@dataclass
class InvoiceEmailJob:
    pdf_path: Path
    subject: str
    html_body: str


def load_config() -> EmailConfig:
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "")
    use_tls = os.getenv("SMTP_TLS", "true").lower() in {"1", "true", "yes"}

    sender = os.getenv("EMAIL_SENDER", smtp_user)
    recipient = os.getenv("EMAIL_RECIPIENT", "madesscode@gmail.com")
    subject_template = os.getenv("EMAIL_SUBJECT", "Invoice {invoice_number}")
    dry_run = os.getenv("DRY_RUN", "true").lower() in {"1", "true", "yes"}

    return EmailConfig(
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_pass=smtp_pass,
        use_tls=use_tls,
        sender=sender,
        recipient=recipient,
        subject_template=subject_template,
        dry_run=dry_run,
    )


def list_pdf_files(folder: Path) -> List[Path]:
    if not folder.exists():
        raise FileNotFoundError(f"Folder tidak ditemukan: {folder}")

    pdfs = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"]
    return sorted(pdfs, key=lambda p: p.name.lower())


def extract_invoice_number(pdf_path: Path) -> str:
    # Ambil angka pertama pada nama file sebagai nomor invoice
    name = pdf_path.stem
    digits = [ch for ch in name if ch.isdigit()]
    if digits:
        # jika ada banyak digit terpisah, gabungkan
        return "".join(digits)
    return name


def format_file_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.0f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def format_datetime(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%d %b %Y, %H:%M")


def build_email_job(pdf_path: Path, cfg: EmailConfig) -> InvoiceEmailJob:
        invoice_number = extract_invoice_number(pdf_path)
        subject = cfg.subject_template.format(invoice_number=invoice_number, filename=pdf_path.name)

        file_stat = pdf_path.stat()
        file_size = format_file_size(file_stat.st_size)
        file_modified = format_datetime(file_stat.st_mtime)

        html_body = f"""
        <html>
            <body style="margin:0;padding:0;background:#f5f7fb;font-family: Arial, sans-serif;color:#222;">
                <div style="max-width:640px;margin:0 auto;padding:24px;">
                    <div style="background:#ffffff;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,0.06);overflow:hidden;">
                        <div style="background:#1f4b99;padding:18px 24px;color:#fff;">
                            <div style="font-size:14px;opacity:0.9;">Invoice Notification</div>
                            <div style="font-size:22px;font-weight:bold;">Invoice #{invoice_number}</div>
                        </div>
                        <div style="padding:24px;">
                            <p style="margin:0 0 12px;">Halo,</p>
                            <p style="margin:0 0 16px;">Berikut ringkasan invoice Anda. File PDF terlampir pada email ini.</p>

                            <div style="border:1px solid #e5e9f2;border-radius:10px;padding:16px;background:#f9fbff;">
                                <div style="font-weight:bold;margin-bottom:10px;">Detail Invoice</div>
                                <table style="width:100%;border-collapse:collapse;font-size:14px;">
                                    <tr>
                                        <td style="padding:6px 0;color:#667;">Nomor</td>
                                        <td style="padding:6px 0;font-weight:bold;">{invoice_number}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:6px 0;color:#667;">Nama file</td>
                                        <td style="padding:6px 0;">{pdf_path.name}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:6px 0;color:#667;">Ukuran</td>
                                        <td style="padding:6px 0;">{file_size}</td>
                                    </tr>
                                    <tr>
                                        <td style="padding:6px 0;color:#667;">Terakhir diubah</td>
                                        <td style="padding:6px 0;">{file_modified}</td>
                                    </tr>
                                </table>
                            </div>

                            <div style="margin-top:18px;padding:14px 16px;border-left:4px solid #1f4b99;background:#f4f7ff;border-radius:8px;">
                                <div style="font-weight:bold;margin-bottom:6px;">Cara cepat membaca</div>
                                <ol style="margin:0 0 0 18px;padding:0;font-size:14px;">
                                    <li>Buka file PDF yang terlampir.</li>
                                    <li>Periksa nomor invoice dan nominal.</li>
                                    <li>Simpan dokumen untuk arsip.</li>
                                </ol>
                            </div>

                            <div style="margin:22px 0 6px;">
                                <span style="display:inline-block;background:#1f4b99;color:#fff;padding:10px 16px;border-radius:6px;font-size:14px;">
                                    📎 Lampiran: {pdf_path.name}
                                </span>
                            </div>

                            <p style="margin:12px 0 0;color:#667;font-size:12px;">Email ini dikirim otomatis. Jika ada pertanyaan, balas email ini.</p>
                        </div>
                    </div>
                    <div style="text-align:center;color:#9aa4b2;font-size:11px;margin-top:10px;">Invoice Auto Mailer</div>
                </div>
            </body>
        </html>
        """.strip()

        return InvoiceEmailJob(pdf_path=pdf_path, subject=subject, html_body=html_body)


def attach_pdf(msg: EmailMessage, pdf_path: Path) -> None:
    mime_type, _ = mimetypes.guess_type(pdf_path.name)
    if mime_type is None:
        mime_type = "application/pdf"
    maintype, subtype = mime_type.split("/", 1)

    with open(pdf_path, "rb") as f:
        pdf_data = f.read()

    msg.add_attachment(
        pdf_data,
        maintype=maintype,
        subtype=subtype,
        filename=pdf_path.name,
    )


def send_single_email(cfg: EmailConfig, job: InvoiceEmailJob) -> None:
    msg = EmailMessage()
    msg["From"] = cfg.sender
    msg["To"] = cfg.recipient
    msg["Subject"] = job.subject
    msg.set_content(
        f"Invoice #{extract_invoice_number(job.pdf_path)} terlampir. "
        f"Nama file: {job.pdf_path.name}"
    )
    msg.add_alternative(job.html_body, subtype="html")
    attach_pdf(msg, job.pdf_path)

    if cfg.dry_run:
        print(f"[DRY-RUN] Kirim: {job.pdf_path.name} -> {cfg.recipient}")
        return

    if not cfg.smtp_user or not cfg.smtp_pass:
        raise ValueError("SMTP_USER dan SMTP_PASS harus diisi untuk pengiriman email.")

    with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port) as server:
        if cfg.use_tls:
            server.starttls()
        server.login(cfg.smtp_user, cfg.smtp_pass)
        server.send_message(msg)

    print(f"[SENT] {job.pdf_path.name} -> {cfg.recipient}")


def run_batch_send(output_folder: Path) -> None:
    cfg = load_config()
    pdf_files = list_pdf_files(output_folder)

    if not pdf_files:
        print(f"Tidak ada PDF di folder: {output_folder}")
        return

    print("=" * 60)
    print("📧 BATCH INVOICE EMAIL SENDER")
    print("=" * 60)
    print(f"Folder: {output_folder}")
    print(f"Jumlah PDF: {len(pdf_files)}")
    print(f"Recipient: {cfg.recipient}")
    print(f"Dry-run: {cfg.dry_run}")
    print("-" * 60)

    for pdf_path in pdf_files:
        job = build_email_job(pdf_path, cfg)
        send_single_email(cfg, job)

    print("-" * 60)
    print("Selesai.")


def main() -> None:
    # Default output folder dari project saat ini
    output_folder = Path("output")
    run_batch_send(output_folder)


if __name__ == "__main__":
    main()
