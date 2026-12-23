# TERA v0.1

**Tekind Employee Readiness & Advancement**  
Belajar Terarah, Kompetensi Teruji.

Versi pilot yang dapat dijalankan secara lokal. Frontend Next.js/React/TypeScript, backend Django REST Framework, PostgreSQL untuk Docker, SQLite untuk uji lokal, Celery/Redis untuk antrean Docker. Ini aplikasi khusus dengan source code, bukan gambar dashboard. Tidak ada tautan aplikasi produksi yang sudah dipublikasikan.

## Cara termudah: Docker Desktop

1. Instal Docker Desktop dan Python 3.12 atau lebih baru. Ekstrak paket ini.
2. Buka terminal pada folder `tera`.
3. Jalankan:

```sh
python setup_tera.py
docker compose up --build
```

   Atau klik dua kali **START_DOCKER.bat** (Windows) / jalankan `./start_docker.sh` (macOS/Linux). Skrip ini menjalankan kedua langkah di atas di latar belakang. Lihat log dengan `docker compose logs -f`.

4. Tunggu migrasi serta build selesai, lalu buka **http://localhost:3001**.
5. Username awal: `admin` atau `hr`. Akun lain dibuat dari **Administrasi → Data Karyawan** atau sync karyawan CMMS. Data demo (akun dan kelas contoh) hanya dimuat bila `seed_demo` dijalankan tanpa `--no-demo`. Kata sandi awal dibuat acak oleh langkah pertama dan ditampilkan di terminal. Jika terlewat, lihat `SEED_PASSWORD` pada `.env` lokal. Jangan membagikan berkas tersebut.
6. Klik avatar di kanan atas untuk mengganti kata sandi akun. Ganti semua kata sandi awal sebelum uji dengan pengguna lain.

`docker compose down` menghentikan layanan. Data tetap berada pada volume. Jangan menambahkan `-v` bila data ingin dipertahankan. Port dibatasi ke komputer lokal pada konfigurasi ini.

## Menjalankan pada Windows dengan satu berkas

Jika Python 3.12+ dan Node.js 24 sudah terpasang, klik dua kali **START_TERA.bat**. Berkas ini menyiapkan dependensi dan menjalankan aplikasi lokal. Instalasi pertama memerlukan internet. Buka http://localhost:3000 setelah server siap. Simpan kata sandi acak yang muncul. Biarkan jendela terminal tetap terbuka selama menggunakan aplikasi.

## Alternatif tanpa Docker

Siapkan Python 3.12+, Node.js 24, dan npm. Pada Windows gunakan PowerShell.

```sh
python setup_tera.py
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\python -m pip install -r backend\requirements.lock.txt
cd frontend
npm ci
cd ..
python start_local.py
```

Linux/macOS:

```sh
.venv/bin/python -m pip install -r backend/requirements.lock.txt
cd frontend
npm ci
cd ..
python start_local.py
```

Buka http://localhost:3000. Mode ini menggunakan SQLite dan menjalankan ekstraksi materi secara langsung dalam proses, sehingga dokumen besar dapat memerlukan waktu. Docker menggunakan PostgreSQL dan worker Celery terpisah.

## Alur uji yang dianjurkan

1. Masuk sebagai `admin`. Buka **Administrasi → Data Karyawan**. Buat akun, tentukan jabatan, lokasi, peran dan atasan. Riwayat perubahan jabatan/lokasi disimpan.
2. Buka **Kompetensi**. Tersedia 43 kompetensi dengan 387 standar untuk sembilan jabatan dari rancangan SOM. Sepuluh kompetensi tambahan dari katalog tidak otomatis memperoleh target jabatan.
3. Buka **Materi dan Pemetaan → Unggah Materi**. Unggah PDF yang memiliki teks, DOCX, PPTX, TXT atau MD. Maksimal 20 MB.
4. Tinjau usulan kata kunci, kutipan dan kode kompetensi. Tambahkan atau hapus pilihan, isi alasan pengesahan, lalu terbitkan. Materi terbit tidak dapat ditimpa; unggah versi baru.
5. **Katalog Pelatihan → Buat Pelatihan** menyediakan pembuatan kelas satu materi utama, tautan sumber, dan satu pertanyaan kuis opsional. Pilih materi terbit serta kompetensi pendukung. Peserta dapat mengunduh berkas terkait dari halaman belajarnya. API mendukung beberapa materi dan pertanyaan. Penyunting kuis visual lanjutan belum tersedia.
6. **Pembelajaran Saya → Tugaskan Pelatihan** untuk memberikan kelas kepada karyawan. Masuk sebagai karyawan yang ditugaskan untuk membaca materi dan mengikuti kelas beserta kuisnya.
7. **Asesmen → Jadwalkan Asesmen**. Peserta mengirim uraian dan berkas bukti. Masuk sebagai asesor yang ditunjuk untuk menilai rubrik serta mengesahkan. Penyelesaian kelas dan kuis tidak mengubah kompetensi.
8. **Rencana Pengembangan**: buat sasaran, mentor, tenggat dan pelatihan pendukung. Pengesahan menugaskan kelas bila tersedia.
9. **HSE** dan **Kinerja**: catat data beserta bukti, kemudian validasi melalui atasan. Data kosong tidak menjadi nol; temuan kritis terbuka menahan skor HSE.
10. **Administrasi → Integrasi CMMS**: unduh template, sesuaikan NIK dan lokasi, lalu impor CSV. Kunci sistem sumber + ID WO mencegah duplikasi. Jika ada baris tidak valid, seluruh impor dibatalkan.
11. **Laporan**: unduh rekap pembelajaran CSV sesuai lingkup akun. **Administrasi → Jejak Audit** menampilkan tindakan penting.

## Hak akses

| Peran | Lingkup |
| --- | --- |
| Karyawan | Data dan pembelajaran sendiri, katalog terbit, bukti asesmen sendiri. |
| Atasan/manager | Data sendiri dan bawahan langsung, penugasan belajar, rencana pengembangan, penjadwalan asesmen, penilaian HSE/KPI bawahan. |
| Asesor | Data pribadi dan asesmen yang secara khusus ditugaskan kepadanya; bukan seluruh data karyawan. |
| HR/admin | Pengelolaan data, standar, pemetaan materi, kelas, laporan dan audit. |

Backend memeriksa kewenangan pada setiap operasi. Asesor harus ditunjuk pada asesmen dan tidak dapat mengesahkan dirinya sendiri. Akses file mengikuti akses materi atau asesmen; file tidak disajikan sebagai direktori publik.

## Data dan merek

- `backend/core/data/som_seed.json` diturunkan dari dua workbook rancangan SOM: matriks kompetensi/KPI revisi November 2026 dan katalog materi YouTube/PPT. Register kandidat berisi 53 materi. Nama contoh karyawan bukan data personel aktual.
- Sumber eksternal dari katalog tidak diperiksa ulang dalam pengembangan ini. Kandidat tetap draf dan tidak disamakan dengan materi resmi perusahaan.
- Kelas demonstrasi hanya dimuat dengan `python backend/manage.py seed_demo` (tanpa `--no-demo`) dan bukan prosedur operasional atau pelatihan otorisasi.
- Logo modular T mengikuti desain yang disetujui, dengan simbol Jaya dalam modul hijau kebiruan. Navbar memakai logo navy di kotak putih; logo Jaya lengkap ditampilkan di bawah.
- Font Inter disertakan secara lokal dengan lisensi pada `frontend/public/INTER-LICENSE.txt`.

## Batas versi pilot

- Fitur AI (Sumopod, diatur di **Administrasi → Pengaturan AI**) hanya membuat draf/saran dan tidak menyimpan apa pun tanpa tindakan pengguna: pemetaan materi, penyusunan kelas dari dokumen, PDF modul, tutor peserta (Tanya AI), saran rubrik asesor, saran pengembangan dan mentor, ringkasan kinerja tim, analisis kuis, ide kelas dari WO, pemeriksaan kelas, dan alat per modul (ringkasan, checklist, sederhanakan, terjemahkan). Nama karyawan diganti kode sebelum dikirim pada saran pengembangan dan ringkasan tim; uraian bukti asesmen dan isi materi dikirim apa adanya. Tanpa API key, pemetaan kembali ke kata kunci lokal dan tombol AI disembunyikan. Pastikan penggunaan layanan AI eksternal sesuai kebijakan data perusahaan.
- OCR, transkripsi video, SCORM/xAPI, konferensi video, sertifikat PDF dan email/notifikasi terjadwal belum diimplementasikan. Video dapat dirujuk melalui tautan yang ditinjau pengelola.
- Integrasi CMMS tersedia lewat CSV; **konektor API dan integrasi absensi langsung belum aktif** karena spesifikasi sistem sumber belum tersedia.
- KPI berupa indikator rasio per catatan, belum mesin pembobotan menyeluruh. HSE berupa observasi per kriteria, belum agregasi enam kriteria per jabatan. Jangan menggunakan skor pilot untuk keputusan remunerasi otomatis.
- Standar kompetensi berasal dari rancangan yang perlu disahkan. Rubrik contoh terdiri atas pengetahuan, praktik dan keselamatan; level akhir menggunakan nilai terendah. Masa tinjau contoh 365 hari. Definisi level dan rubrik perlu ditetapkan perusahaan sebelum produksi.
- Tidak ada pembaruan otomatis kewenangan kerja atau pembatasan penugasan pada CMMS.
- Dashboard menandai data sebagai demonstrasi. Untuk produksi, hapus kelas/akun demo, sesuaikan label pada frontend, tentukan organisasi, dan lakukan uji penerimaan pengguna.

## Sebelum dipasang untuk banyak pengguna

Gunakan domain HTTPS, `DEBUG=0`, `COOKIE_SECURE=1`, rahasia baru dan daftar host/origin spesifik. Konfigurasi saat ini hanya untuk akses lokal. Persiapkan cadangan PostgreSQL dan volume unggahan, pemantauan worker, tinjauan akses, pemindaian unggahan dan kebijakan retensi. Sesuaikan prosedur operasi dengan tim TI perusahaan. Penyimpanan pilot menggunakan volume file privat; penyimpanan objek S3 belum dihubungkan.

## Pengujian

```sh
.venv/bin/python backend/manage.py test core
cd frontend
npm run typecheck
npm run build
```

Pada Windows ganti interpreter dengan `.venv\Scripts\python`. Pengujian backend mencakup pembatasan lingkup pengguna, peningkatan peran, kuis, bukti asesmen, unggahan, pengesahan, impor CMMS, HSE dan KPI. Lihat `docs/VALIDASI.md` untuk hasil verifikasi paket ini.
