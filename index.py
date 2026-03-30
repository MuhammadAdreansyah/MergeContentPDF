"""
PDF Merger - Script untuk menggabungkan multiple PDF menjadi satu file
Author: PDF Merger Tool
Description: Tool dinamis untuk merge 2 hingga ribuan file PDF dengan opsi hilangkan margin
"""

import os
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Tuple
from io import BytesIO

# Check dan import library yang diperlukan
try:
    from pypdf import PdfReader, PdfWriter, PageObject, Transformation
except ImportError:
    print("Library 'pypdf' belum terinstall.")
    print("Silakan jalankan: pip install pypdf")
    sys.exit(1)

try:
    from PIL import Image
except ImportError:
    print("Library 'Pillow' belum terinstall.")
    print("Silakan jalankan: pip install Pillow")
    sys.exit(1)

try:
    import fitz  # PyMuPDF
except ImportError:
    print("Library 'PyMuPDF' belum terinstall.")
    print("Silakan jalankan: pip install pymupdf")
    sys.exit(1)


class PDFMerger:
    """
    Class untuk menangani operasi merge PDF.
    Mendukung merge dari 2 hingga ribuan file PDF.
    """
    
    def __init__(self, source_folder: str, output_folder: Optional[str] = None):
        """
        Inisialisasi PDF Merger.
        
        Args:
            source_folder: Folder yang berisi file-file PDF yang akan di-merge
            output_folder: Folder output untuk hasil merge (default: sama dengan source)
        """
        self.source_folder = Path(source_folder)
        self.output_folder = Path(output_folder) if output_folder else self.source_folder.parent
        self.pdf_files: List[Path] = []
        
        # Validasi folder source
        if not self.source_folder.exists():
            raise FileNotFoundError(f"Folder '{self.source_folder}' tidak ditemukan!")
        
        # Buat folder output jika belum ada
        self.output_folder.mkdir(parents=True, exist_ok=True)
    
    def scan_pdf_files(self, sort_by: str = "name") -> List[Path]:
        """
        Scan semua file PDF dalam folder source.
        
        Args:
            sort_by: Metode sorting ('name', 'date', 'size', 'invoice')
                    - name: Sort berdasarkan nama file (A-Z)
                    - date: Sort berdasarkan tanggal modifikasi
                    - size: Sort berdasarkan ukuran file
                    - invoice: Sort berdasarkan nomor invoice (INV/DO dikelompokkan per nomor)
        
        Returns:
            List path file PDF yang ditemukan
        """
        import re
        
        # Scan semua file PDF (case-insensitive)
        self.pdf_files = [
            f for f in self.source_folder.iterdir() 
            if f.is_file() and f.suffix.lower() == '.pdf'
        ]
        
        # Sorting berdasarkan parameter
        if sort_by == "name":
            self.pdf_files.sort(key=lambda x: x.name.lower())
        elif sort_by == "date":
            self.pdf_files.sort(key=lambda x: x.stat().st_mtime)
        elif sort_by == "size":
            self.pdf_files.sort(key=lambda x: x.stat().st_size)
        elif sort_by == "invoice":
            # Custom sorting untuk invoice: kelompokkan berdasarkan nomor, INV sebelum DO
            def extract_invoice_key(filepath: Path) -> Tuple[int, int]:
                """
                Extract nomor dan tipe dari nama file invoice.
                Return tuple (nomor, tipe_priority) untuk sorting.
                tipe_priority: 0=INV, 1=DO, 2=lainnya
                """
                filename = filepath.stem.upper()  # Nama file tanpa ekstensi
                
                # Cari nomor dalam nama file (angka 4-10 digit)
                numbers = re.findall(r'\d{4,10}', filename)
                invoice_number = int(numbers[0]) if numbers else 999999999
                
                # Tentukan prioritas tipe dokumen
                if 'INV' in filename or 'INVOICE' in filename:
                    type_priority = 0  # INV di urutan pertama
                elif 'DO' in filename or 'DELIVERY' in filename:
                    type_priority = 1  # DO di urutan kedua
                elif 'PO' in filename or 'PURCHASE' in filename:
                    type_priority = 2  # PO di urutan ketiga
                else:
                    type_priority = 3  # Lainnya di urutan terakhir
                
                return (invoice_number, type_priority)
            
            self.pdf_files.sort(key=extract_invoice_key)
        
        return self.pdf_files
    
    def get_pdf_info(self) -> None:
        """Menampilkan informasi semua PDF yang akan di-merge."""
        if not self.pdf_files:
            print("Tidak ada file PDF yang ditemukan!")
            return
        
        print("\n" + "=" * 60)
        print("📄 DAFTAR FILE PDF YANG AKAN DI-MERGE")
        print("=" * 60)
        
        total_pages = 0
        total_size = 0
        
        for idx, pdf_path in enumerate(self.pdf_files, 1):
            try:
                reader = PdfReader(pdf_path)
                num_pages = len(reader.pages)
                file_size = pdf_path.stat().st_size / 1024  # KB
                
                total_pages += num_pages
                total_size += file_size
                
                print(f"{idx:4}. {pdf_path.name}")
                print(f"       └── Pages: {num_pages} | Size: {file_size:.2f} KB")
            except Exception as e:
                print(f"{idx:4}. {pdf_path.name} [ERROR: {e}]")
        
        print("-" * 60)
        print(f"📊 Total: {len(self.pdf_files)} files | {total_pages} pages | {total_size:.2f} KB")
        print("=" * 60 + "\n")
    
    def merge(
        self, 
        output_filename: Optional[str] = None,
        show_progress: bool = True
    ) -> Path:
        """
        Merge semua PDF menjadi satu file.
        
        Args:
            output_filename: Nama file output (default: auto-generate dengan timestamp)
            show_progress: Tampilkan progress merge
        
        Returns:
            Path file hasil merge
        """
        if not self.pdf_files:
            raise ValueError("Tidak ada file PDF untuk di-merge! Jalankan scan_pdf_files() terlebih dahulu.")
        
        if len(self.pdf_files) < 2:
            raise ValueError("Minimal 2 file PDF diperlukan untuk merge!")
        
        # Generate nama file output jika tidak disediakan
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"merged_{timestamp}.pdf"
        
        # Pastikan ekstensi .pdf
        if not output_filename.lower().endswith('.pdf'):
            output_filename += '.pdf'
        
        output_path = self.output_folder / output_filename
        
        # Proses merge
        writer = PdfWriter()
        total_files = len(self.pdf_files)
        merged_pages = 0
        
        print("\n🔄 Memulai proses merge...")
        print("-" * 60)
        
        for idx, pdf_path in enumerate(self.pdf_files, 1):
            try:
                reader = PdfReader(pdf_path)
                num_pages = len(reader.pages)
                
                # Tambahkan semua halaman ke writer
                for page in reader.pages:
                    writer.add_page(page)
                
                merged_pages += num_pages
                
                if show_progress:
                    progress = (idx / total_files) * 100
                    print(f"[{progress:5.1f}%] ✅ {pdf_path.name} ({num_pages} pages)")
                    
            except Exception as e:
                print(f"[ERROR] ❌ {pdf_path.name}: {e}")
                continue
        
        # Simpan file hasil merge
        print("-" * 60)
        print("💾 Menyimpan file hasil merge...")
        
        with open(output_path, 'wb') as output_file:
            writer.write(output_file)
        
        output_size = output_path.stat().st_size / 1024  # KB
        
        print("\n" + "=" * 60)
        print("✨ MERGE BERHASIL!")
        print("=" * 60)
        print(f"📁 Output: {output_path}")
        print(f"📄 Total halaman: {merged_pages}")
        print(f"📦 Ukuran file: {output_size:.2f} KB")
        print("=" * 60 + "\n")
        
        return output_path
    
    def merge_specific_files(
        self, 
        file_list: List[str],
        output_filename: Optional[str] = None
    ) -> Path:
        """
        Merge file PDF tertentu berdasarkan list nama file.
        
        Args:
            file_list: List nama file yang akan di-merge (urutan sesuai list)
            output_filename: Nama file output
        
        Returns:
            Path file hasil merge
        """
        # Set pdf_files berdasarkan list yang diberikan
        self.pdf_files = []
        
        for filename in file_list:
            file_path = self.source_folder / filename
            if file_path.exists():
                self.pdf_files.append(file_path)
            else:
                print(f"⚠️ Warning: File '{filename}' tidak ditemukan, dilewati.")
        
        return self.merge(output_filename)

    def merge_invoice_pairs(
        self,
        dpi: int = 200,
        auto_crop: bool = True,
        threshold: int = 245,
        padding: int = 10,
        page_size: str = "A4",
        gap: int = 15
    ) -> List[Path]:
        """
        Merge pasangan INV dan DO berdasarkan nomor invoice yang sama.
        Setiap pasangan akan menjadi 1 file PDF dengan nama berdasarkan nomor INV.
        
        Contoh:
        - INV 46002.pdf + DO 46002.pdf → INV 46002.pdf (merged)
        - INV 46029.pdf + DO 46029.pdf → INV 46029.pdf (merged)
        
        Args:
            dpi: Resolusi render (default: 200)
            auto_crop: Hilangkan margin putih otomatis
            threshold: Threshold deteksi putih
            padding: Padding di sekitar konten
            page_size: Ukuran halaman output
            gap: Jarak antar konten dalam pixels
        
        Returns:
            List path file hasil merge
        """
        import re
        from collections import defaultdict
        
        if not self.pdf_files:
            raise ValueError("Tidak ada file PDF! Jalankan scan_pdf_files() terlebih dahulu.")
        
        print("\n🔄 Memulai proses merge invoice pairs...")
        print("-" * 60)
        
        # Kelompokkan file berdasarkan nomor invoice
        invoice_groups: dict = defaultdict(dict)
        
        for pdf_path in self.pdf_files:
            filename = pdf_path.stem.upper()
            
            # Extract nomor invoice (4-10 digit angka)
            numbers = re.findall(r'\d{4,10}', filename)
            if not numbers:
                print(f"⚠️ Warning: Tidak dapat menemukan nomor di '{pdf_path.name}', dilewati.")
                continue
            
            invoice_number = numbers[0]
            
            # Tentukan tipe dokumen
            if 'INV' in filename or 'INVOICE' in filename:
                invoice_groups[invoice_number]['INV'] = pdf_path
            elif 'DO' in filename or 'DELIVERY' in filename:
                invoice_groups[invoice_number]['DO'] = pdf_path
            else:
                # Dokumen lain, masukkan ke kategori OTHER
                if 'OTHER' not in invoice_groups[invoice_number]:
                    invoice_groups[invoice_number]['OTHER'] = []
                invoice_groups[invoice_number]['OTHER'].append(pdf_path)
        
        print(f"📊 Ditemukan {len(invoice_groups)} grup invoice")
        print("-" * 60)

        # Deteksi anomali: INV/DO yang tidak memiliki pasangan
        anomaly_details = []
        anomaly_total_pages = 0

        for invoice_number, docs in sorted(invoice_groups.items()):
            has_inv = 'INV' in docs
            has_do = 'DO' in docs

            if has_inv == has_do:
                continue

            if has_inv:
                anomaly_file = docs['INV']
                missing_type = 'DO'
                available_type = 'INV'
            else:
                anomaly_file = docs['DO']
                missing_type = 'INV'
                available_type = 'DO'

            pages = self._get_pdf_page_count(anomaly_file)
            anomaly_total_pages += pages

            anomaly_details.append({
                'invoice_number': invoice_number,
                'available_type': available_type,
                'missing_type': missing_type,
                'file_name': anomaly_file.name,
                'pages': pages,
            })

        # Ringkasan anomali akan ditampilkan di akhir proses agar mudah ditemukan.
        
        # Ukuran halaman dalam pixels (berdasarkan DPI)
        page_sizes = {
            "A4": (int(8.27 * dpi), int(11.69 * dpi)),
            "Letter": (int(8.5 * dpi), int(11 * dpi)),
            "Legal": (int(8.5 * dpi), int(14 * dpi)),
        }
        
        page_width, page_height = page_sizes.get(page_size, page_sizes["A4"])
        page_margin = int(0.3 * dpi)
        content_width = page_width - (2 * page_margin)
        content_height = page_height - (2 * page_margin)
        
        output_files: List[Path] = []
        total_groups = len(invoice_groups)
        
        for idx, (invoice_number, docs) in enumerate(sorted(invoice_groups.items()), 1):
            progress = (idx / total_groups) * 100
            
            # Kumpulkan file untuk grup ini (urutan: INV dulu, lalu DO)
            files_to_merge: List[Path] = []
            
            if 'INV' in docs:
                files_to_merge.append(docs['INV'])
            if 'DO' in docs:
                files_to_merge.append(docs['DO'])
            if 'OTHER' in docs:
                files_to_merge.extend(docs['OTHER'])
            
            if not files_to_merge:
                continue
            
            # Nama output berdasarkan INV
            output_filename = f"INV {invoice_number}.pdf"
            output_path = self.output_folder / output_filename
            
            print(f"[{progress:5.1f}%] 📁 Grup {invoice_number}:")
            for f in files_to_merge:
                print(f"         └── {f.name}")
            
            # Kumpulkan semua gambar dari file-file dalam grup ini
            all_images: List[Image.Image] = []
            
            for pdf_path in files_to_merge:
                try:
                    doc = fitz.open(pdf_path)
                    num_pages = len(doc)
                    doc.close()
                    
                    for page_num in range(num_pages):
                        img = self._pdf_page_to_image(pdf_path, page_num, dpi)
                        
                        if auto_crop:
                            img = self._crop_whitespace(img, threshold, padding)
                        
                        if img.width > content_width:
                            ratio = content_width / img.width
                            new_height = int(img.height * ratio)
                            img = img.resize((content_width, new_height), Image.Resampling.LANCZOS)
                        
                        all_images.append(img)
                        
                except Exception as e:
                    print(f"         ❌ Error: {pdf_path.name}: {e}")
                    continue
            
            if not all_images:
                print(f"         ⚠️ Tidak ada halaman yang berhasil diproses")
                continue
            
            # Buat halaman-halaman PDF
            pdf_pages: List[Image.Image] = []
            current_page = Image.new('RGB', (page_width, page_height), 'white')
            current_y = page_margin
            
            for img in all_images:
                if current_y + img.height > page_height - page_margin:
                    if current_y > page_margin:
                        pdf_pages.append(current_page)
                    current_page = Image.new('RGB', (page_width, page_height), 'white')
                    current_y = page_margin
                
                if img.height > content_height:
                    remaining_img = img
                    while remaining_img.height > 0:
                        available_height = page_height - page_margin - current_y
                        
                        if remaining_img.height <= available_height:
                            x_offset = page_margin + (content_width - remaining_img.width) // 2
                            current_page.paste(remaining_img, (x_offset, current_y))
                            current_y += remaining_img.height + gap
                            break
                        else:
                            crop_height = available_height
                            cropped = remaining_img.crop((0, 0, remaining_img.width, crop_height))
                            x_offset = page_margin + (content_width - cropped.width) // 2
                            current_page.paste(cropped, (x_offset, current_y))
                            
                            pdf_pages.append(current_page)
                            current_page = Image.new('RGB', (page_width, page_height), 'white')
                            current_y = page_margin
                            
                            remaining_img = remaining_img.crop((0, crop_height, remaining_img.width, remaining_img.height))
                else:
                    x_offset = page_margin + (content_width - img.width) // 2
                    current_page.paste(img, (x_offset, current_y))
                    current_y += img.height + gap
            
            if current_y > page_margin:
                pdf_pages.append(current_page)
            
            # Simpan PDF
            if pdf_pages:
                pdf_pages[0].save(
                    output_path,
                    "PDF",
                    resolution=dpi,
                    save_all=True,
                    append_images=pdf_pages[1:] if len(pdf_pages) > 1 else []
                )
                output_files.append(output_path)
                print(f"         ✅ Disimpan: {output_filename} ({len(pdf_pages)} halaman)")
            
            # Cleanup
            for page in pdf_pages:
                page.close()
            for img in all_images:
                img.close()
        
        print("\n" + "=" * 60)
        print("✨ MERGE INVOICE PAIRS BERHASIL!")
        print("=" * 60)
        print(f"📁 Output folder: {self.output_folder}")
        print(f"📄 Total file dihasilkan: {len(output_files)}")

        if anomaly_details:
            print("-" * 60)
            print("🚨 RINGKASAN ANOMALI PASANGAN INV/DO")
            print("   File berikut tidak memiliki pasangan merge:")
            for idx, item in enumerate(anomaly_details, 1):
                single_page_note = " (single page)" if item['pages'] == 1 else ""
                print(
                    f"   {idx:2}. No {item['invoice_number']} | Ada {item['available_type']} | "
                    f"Kurang {item['missing_type']} | {item['file_name']} | "
                    f"{item['pages']} halaman{single_page_note}"
                )
            print("-" * 60)
            print(f"📌 Total file anomali: {len(anomaly_details)}")
            print(f"📌 Total halaman anomali: {anomaly_total_pages}")
        else:
            print("-" * 60)
            print("✅ RINGKASAN ANOMALI: tidak ada, semua pasangan INV/DO lengkap.")

        print("=" * 60 + "\n")
        
        return output_files

    def _get_pdf_page_count(self, pdf_path: Path) -> int:
        """Ambil jumlah halaman PDF dengan fallback 0 jika gagal dibaca."""
        try:
            reader = PdfReader(pdf_path)
            return len(reader.pages)
        except Exception:
            return 0

    def _pdf_page_to_image(self, pdf_path: Path, page_num: int, dpi: int = 150) -> Image.Image:
        """Convert halaman PDF ke gambar PIL."""
        doc = fitz.open(pdf_path)
        page = doc[page_num]
        
        # Render halaman ke pixmap
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        
        # Convert ke PIL Image
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()
        
        return img
    
    def _detect_content_bounds(self, img: Image.Image, threshold: int = 250, padding: int = 5) -> Tuple[int, int, int, int]:
        """
        Deteksi batas konten (area non-putih) dalam gambar.
        
        Args:
            img: PIL Image
            threshold: Nilai threshold untuk menentukan pixel putih (0-255)
            padding: Padding tambahan di sekitar konten (pixels)
        
        Returns:
            Tuple (left, top, right, bottom) batas konten
        """
        # Convert ke grayscale untuk deteksi
        gray = img.convert('L')
        width, height = gray.size
        pixels = gray.load()
        
        if pixels is None:
            return (0, 0, width, height)
        
        # Cari batas atas (top)
        top = 0
        for y in range(height):
            found = False
            for x in range(width):
                pixel_value = int(pixels[x, y])  # type: ignore
                if pixel_value < threshold:
                    top = y
                    found = True
                    break
            if found:
                break
        
        # Cari batas bawah (bottom)
        bottom = height
        for y in range(height - 1, -1, -1):
            found = False
            for x in range(width):
                pixel_value = int(pixels[x, y])  # type: ignore
                if pixel_value < threshold:
                    bottom = y + 1
                    found = True
                    break
            if found:
                break
        
        # Cari batas kiri (left)
        left = 0
        for x in range(width):
            found = False
            for y in range(height):
                pixel_value = int(pixels[x, y])  # type: ignore
                if pixel_value < threshold:
                    left = x
                    found = True
                    break
            if found:
                break
        
        # Cari batas kanan (right)
        right = width
        for x in range(width - 1, -1, -1):
            found = False
            for y in range(height):
                pixel_value = int(pixels[x, y])  # type: ignore
                if pixel_value < threshold:
                    right = x + 1
                    found = True
                    break
            if found:
                break
        
        # Tambahkan padding
        left = max(0, left - padding)
        top = max(0, top - padding)
        right = min(width, right + padding)
        bottom = min(height, bottom + padding)
        
        return (left, top, right, bottom)
    
    def _crop_whitespace(self, img: Image.Image, threshold: int = 250, padding: int = 10) -> Image.Image:
        """Crop area putih dari gambar, sisakan hanya konten."""
        bounds = self._detect_content_bounds(img, threshold, padding)
        return img.crop(bounds)

    def merge_seamless(
        self, 
        output_filename: Optional[str] = None,
        show_progress: bool = True,
        gap: int = 10,
        dpi: int = 150,
        auto_crop: bool = True,
        threshold: int = 250,
        padding: int = 10,
        page_size: str = "A4",
        single_page: bool = False
    ) -> Path:
        """
        Merge semua PDF menjadi file PDF dengan menghilangkan margin putih.
        Menggunakan metode image-based untuk hasil yang lebih akurat.
        
        Args:
            output_filename: Nama file output
            show_progress: Tampilkan progress
            gap: Jarak antar konten dalam pixels (default: 10)
            dpi: Resolusi render (default: 150, lebih tinggi = lebih detail tapi lebih lambat)
            auto_crop: Otomatis hilangkan margin putih (default: True)
            threshold: Threshold untuk deteksi putih (0-255, default: 250)
            padding: Padding di sekitar konten setelah crop (pixels)
            page_size: Ukuran halaman output ("A4", "Letter", "Legal", atau "single")
            single_page: Jika True, gabung semua jadi 1 halaman panjang
        
        Returns:
            Path file hasil merge
        """
        if not self.pdf_files:
            raise ValueError("Tidak ada file PDF untuk di-merge!")
        
        if len(self.pdf_files) < 2:
            raise ValueError("Minimal 2 file PDF diperlukan untuk merge!")
        
        # Generate nama file output
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"merged_seamless_{timestamp}.pdf"
        
        if not output_filename.lower().endswith('.pdf'):
            output_filename += '.pdf'
        
        output_path = self.output_folder / output_filename
        
        # Ukuran halaman dalam pixels (berdasarkan DPI)
        page_sizes = {
            "A4": (int(8.27 * dpi), int(11.69 * dpi)),      # 210mm x 297mm
            "Letter": (int(8.5 * dpi), int(11 * dpi)),      # 216mm x 279mm
            "Legal": (int(8.5 * dpi), int(14 * dpi)),       # 216mm x 356mm
        }
        
        page_width, page_height = page_sizes.get(page_size, page_sizes["A4"])
        page_margin = int(0.3 * dpi)  # Margin 0.3 inch di setiap sisi
        
        content_width = page_width - (2 * page_margin)
        content_height = page_height - (2 * page_margin)
        
        print("\n🔄 Memulai proses merge seamless (tanpa margin)...")
        print(f"📏 Gap antar konten: {gap} pixels")
        print(f"🖼️  DPI: {dpi}")
        print(f"📄 Ukuran halaman: {page_size} ({page_width}x{page_height} px)")
        print(f"✂️  Auto-crop margin: {'Ya' if auto_crop else 'Tidak'}")
        print(f"📑 Mode: {'Single page' if single_page else 'Multi-page'}")
        print("-" * 60)
        
        # Kumpulkan semua gambar yang sudah di-crop
        all_images: List[Image.Image] = []
        total_files = len(self.pdf_files)
        
        for idx, pdf_path in enumerate(self.pdf_files, 1):
            try:
                doc = fitz.open(pdf_path)
                num_pages = len(doc)
                doc.close()
                
                for page_num in range(num_pages):
                    # Convert halaman ke gambar
                    img = self._pdf_page_to_image(pdf_path, page_num, dpi)
                    
                    # Auto-crop margin putih jika diaktifkan
                    if auto_crop:
                        img = self._crop_whitespace(img, threshold, padding)
                    
                    # Resize jika lebih lebar dari content_width
                    if img.width > content_width:
                        ratio = content_width / img.width
                        new_height = int(img.height * ratio)
                        img = img.resize((content_width, new_height), Image.Resampling.LANCZOS)
                    
                    all_images.append(img)
                
                if show_progress:
                    progress = (idx / total_files) * 100
                    print(f"[{progress:5.1f}%] ✅ {pdf_path.name} ({num_pages} pages)")
                    
            except Exception as e:
                print(f"[ERROR] ❌ {pdf_path.name}: {e}")
                continue
        
        if not all_images:
            raise ValueError("Tidak ada halaman yang berhasil diproses!")
        
        print("-" * 60)
        print(f"📄 Total konten: {len(all_images)}")
        
        # Inisialisasi pdf_pages untuk menghindari unbound error
        pdf_pages: List[Image.Image] = []
        
        if single_page:
            # Mode single page (seperti sebelumnya)
            print("🔧 Menggabungkan ke satu halaman...")
            max_width = max(img.width for img in all_images)
            total_height = sum(img.height for img in all_images) + gap * (len(all_images) - 1)
            
            merged_image = Image.new('RGB', (max_width, total_height), 'white')
            current_y = 0
            for img in all_images:
                x_offset = (max_width - img.width) // 2
                merged_image.paste(img, (x_offset, current_y))
                current_y += img.height + gap
            
            print("💾 Menyimpan file PDF...")
            merged_image.save(output_path, "PDF", resolution=dpi)
            merged_image.close()
            
        else:
            # Mode multi-page (halaman normal)
            print("🔧 Membuat halaman-halaman PDF...")
            
            pdf_pages: List[Image.Image] = []
            current_page = Image.new('RGB', (page_width, page_height), 'white')
            current_y = page_margin
            
            for img in all_images:
                # Cek apakah gambar muat di halaman saat ini
                if current_y + img.height > page_height - page_margin:
                    # Simpan halaman saat ini dan buat halaman baru
                    if current_y > page_margin:  # Pastikan halaman tidak kosong
                        pdf_pages.append(current_page)
                    current_page = Image.new('RGB', (page_width, page_height), 'white')
                    current_y = page_margin
                
                # Jika gambar lebih tinggi dari satu halaman, pecah
                if img.height > content_height:
                    # Pecah gambar menjadi beberapa bagian
                    remaining_img = img
                    while remaining_img.height > 0:
                        available_height = page_height - page_margin - current_y
                        
                        if remaining_img.height <= available_height:
                            # Sisa gambar muat di halaman ini
                            x_offset = page_margin + (content_width - remaining_img.width) // 2
                            current_page.paste(remaining_img, (x_offset, current_y))
                            current_y += remaining_img.height + gap
                            break
                        else:
                            # Potong gambar sesuai space yang tersedia
                            crop_height = available_height
                            cropped = remaining_img.crop((0, 0, remaining_img.width, crop_height))
                            x_offset = page_margin + (content_width - cropped.width) // 2
                            current_page.paste(cropped, (x_offset, current_y))
                            
                            # Simpan halaman dan buat baru
                            pdf_pages.append(current_page)
                            current_page = Image.new('RGB', (page_width, page_height), 'white')
                            current_y = page_margin
                            
                            # Sisa gambar
                            remaining_img = remaining_img.crop((0, crop_height, remaining_img.width, remaining_img.height))
                else:
                    # Gambar muat di halaman
                    x_offset = page_margin + (content_width - img.width) // 2
                    current_page.paste(img, (x_offset, current_y))
                    current_y += img.height + gap
            
            # Simpan halaman terakhir jika ada konten
            if current_y > page_margin:
                pdf_pages.append(current_page)
            
            print(f"📑 Total halaman output: {len(pdf_pages)}")
            print("💾 Menyimpan file PDF...")
            
            # Simpan semua halaman sebagai PDF
            if pdf_pages:
                pdf_pages[0].save(
                    output_path, 
                    "PDF", 
                    resolution=dpi,
                    save_all=True,
                    append_images=pdf_pages[1:] if len(pdf_pages) > 1 else []
                )
            
            # Cleanup
            for page in pdf_pages:
                page.close()
        
        # Cleanup images
        for img in all_images:
            img.close()
        
        output_size = output_path.stat().st_size / 1024
        
        print("\n" + "=" * 60)
        print("✨ MERGE SEAMLESS BERHASIL!")
        print("=" * 60)
        print(f"📁 Output: {output_path}")
        if single_page:
            print(f"📄 Total: 1 halaman kontinu ({len(all_images)} konten digabung)")
        else:
            print(f"📄 Total: {len(pdf_pages)} halaman ({len(all_images)} konten digabung)")
        print(f"📦 Ukuran: {output_size:.2f} KB")
        print("=" * 60 + "\n")
        
        return output_path

    def merge_continuous(
        self, 
        output_filename: Optional[str] = None,
        show_progress: bool = True,
        gap: float = 5
    ) -> Path:
        """
        Merge semua PDF menjadi SATU HALAMAN KONTINU (tanpa pemisah halaman).
        Semua konten akan digabung secara vertikal dalam satu halaman panjang.
        
        CATATAN: Mode ini menggabungkan halaman UTUH tanpa memotong margin.
        Untuk hasil terbaik, pastikan PDF sumber sudah tidak memiliki margin besar.
        
        Args:
            output_filename: Nama file output (default: auto-generate dengan timestamp)
            show_progress: Tampilkan progress merge
            gap: Jarak (dalam pts) antar konten halaman (default: 5 pts)
        
        Returns:
            Path file hasil merge
        """
        if not self.pdf_files:
            raise ValueError("Tidak ada file PDF untuk di-merge! Jalankan scan_pdf_files() terlebih dahulu.")
        
        if len(self.pdf_files) < 2:
            raise ValueError("Minimal 2 file PDF diperlukan untuk merge!")
        
        # Generate nama file output jika tidak disediakan
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"merged_continuous_{timestamp}.pdf"
        
        # Pastikan ekstensi .pdf
        if not output_filename.lower().endswith('.pdf'):
            output_filename += '.pdf'
        
        output_path = self.output_folder / output_filename
        
        print("\n🔄 Memulai proses merge continuous...")
        print(f"📏 Gap antar halaman: {gap} pts")
        print("-" * 60)
        
        # Kumpulkan semua halaman dari semua PDF
        all_pages = []
        page_dimensions = []
        total_files = len(self.pdf_files)
        
        for idx, pdf_path in enumerate(self.pdf_files, 1):
            try:
                reader = PdfReader(pdf_path)
                num_pages = len(reader.pages)
                
                for page in reader.pages:
                    media_box = page.mediabox
                    width = float(media_box.width)
                    height = float(media_box.height)
                    
                    all_pages.append(page)
                    page_dimensions.append({'width': width, 'height': height})
                
                if show_progress:
                    progress = (idx / total_files) * 100
                    print(f"[{progress:5.1f}%] ✅ {pdf_path.name} ({num_pages} pages)")
                    
            except Exception as e:
                print(f"[ERROR] ❌ {pdf_path.name}: {e}")
                continue
        
        if not all_pages:
            raise ValueError("Tidak ada halaman yang berhasil dibaca!")
        
        print("-" * 60)
        print(f"📄 Total halaman: {len(all_pages)}")
        
        # Hitung dimensi total
        max_width = max(dim['width'] for dim in page_dimensions)
        total_height = sum(dim['height'] for dim in page_dimensions)
        total_height += gap * (len(all_pages) - 1)
        
        print(f"📐 Dimensi output: {max_width:.0f} x {total_height:.0f} pts")
        
        # Buat halaman gabungan
        merged_page = PageObject.create_blank_page(width=max_width, height=total_height)
        
        current_y = total_height
        for idx, page in enumerate(all_pages):
            dims = page_dimensions[idx]
            current_y -= dims['height']
            x_offset = (max_width - dims['width']) / 2
            
            merged_page.merge_transformed_page(
                page,
                Transformation().translate(tx=x_offset, ty=current_y)
            )
            current_y -= gap
        
        # Simpan hasil
        print("💾 Menyimpan file...")
        
        writer = PdfWriter()
        writer.add_page(merged_page)
        
        with open(output_path, 'wb') as output_file:
            writer.write(output_file)
        
        output_size = output_path.stat().st_size / 1024
        
        print("\n" + "=" * 60)
        print("✨ MERGE CONTINUOUS BERHASIL!")
        print("=" * 60)
        print(f"📁 Output: {output_path}")
        print(f"📄 Total: 1 halaman kontinu ({len(all_pages)} halaman digabung)")
        print(f"📦 Ukuran: {output_size:.2f} KB")
        print("=" * 60 + "\n")
        
        return output_path


def main():
    """Fungsi utama untuk menjalankan PDF Merger."""
    
    # Konfigurasi
    PDF_SOURCE_FOLDER = "pdf"           # Folder berisi file PDF
    OUTPUT_FOLDER = "output"            # Folder untuk hasil merge
    OUTPUT_FILENAME = "hasil_merge.pdf" # Nama file output
    SORT_BY = "invoice"                 # Sorting: 'name', 'date', 'size', 'invoice'
    
    # Mode merge:
    # - "pages"    : Merge normal (setiap halaman tetap terpisah)
    # - "continuous": Merge jadi satu halaman kontinu (tanpa pemisah, dengan margin)
    # - "seamless" : Merge dengan menghilangkan margin putih (RECOMMENDED)
    # - "invoice_pairs": Merge pasangan INV-DO berdasarkan nomor yang sama (UNTUK FAKTUR)
    MERGE_MODE = "invoice_pairs"
    
    print("\n" + "=" * 60)
    print("🔷 PDF MERGER TOOL 🔷")
    print("   Menggabungkan multiple PDF menjadi satu file")
    print("=" * 60)
    
    try:
        # Inisialisasi merger
        merger = PDFMerger(
            source_folder=PDF_SOURCE_FOLDER,
            output_folder=OUTPUT_FOLDER
        )
        
        # Scan file PDF
        pdf_files = merger.scan_pdf_files(sort_by=SORT_BY)
        
        if not pdf_files:
            print("❌ Tidak ada file PDF ditemukan di folder 'pdf'!")
            print("   Pastikan folder 'pdf' berisi file-file PDF yang akan di-merge.")
            return
        
        # Tampilkan informasi PDF
        merger.get_pdf_info()
        
        # Proses merge berdasarkan mode
        if MERGE_MODE == "invoice_pairs":
            print("📌 Mode: INVOICE PAIRS (pasangan INV-DO per nomor)")
            output_paths = merger.merge_invoice_pairs(
                dpi=200,            # Resolusi (150=standard, 200=good, 300=high quality)
                auto_crop=True,     # Hilangkan margin putih otomatis
                threshold=245,      # Threshold deteksi putih (240-250)
                padding=10,         # Padding di sekitar konten
                page_size="A4",     # Ukuran halaman: "A4", "Letter", "Legal"
                gap=15              # Jarak antar konten (pixels)
            )
            print(f"✅ {len(output_paths)} file berhasil dibuat di folder: {OUTPUT_FOLDER}")
        elif MERGE_MODE == "seamless":
            print("📌 Mode: SEAMLESS (tanpa margin putih)")
            output_path = merger.merge_seamless(
                output_filename=OUTPUT_FILENAME,
                gap=15,             # Jarak antar konten (pixels)
                dpi=200,            # Resolusi (150=standard, 200=good, 300=high quality)
                auto_crop=True,     # Hilangkan margin putih otomatis
                threshold=245,      # Threshold deteksi putih (240-250)
                padding=10,         # Padding di sekitar konten
                page_size="A4",     # Ukuran halaman: "A4", "Letter", "Legal"
                single_page=False   # False=multi-page (normal), True=satu halaman panjang
            )
            print(f"✅ File berhasil disimpan di: {output_path}")
        elif MERGE_MODE == "continuous":
            print("📌 Mode: CONTINUOUS (satu halaman tanpa pemisah)")
            output_path = merger.merge_continuous(
                output_filename=OUTPUT_FILENAME,
                gap=5
            )
            print(f"✅ File berhasil disimpan di: {output_path}")
        else:
            print("📌 Mode: PAGES (halaman terpisah)")
            output_path = merger.merge(output_filename=OUTPUT_FILENAME)
            print(f"✅ File berhasil disimpan di: {output_path}")
        
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
    except ValueError as e:
        print(f"❌ Error: {e}")
    except Exception as e:
        print(f"❌ Terjadi kesalahan: {e}")


if __name__ == "__main__":
    main()
