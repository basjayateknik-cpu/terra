# Validasi TERA v0.1

Tanggal pemeriksaan: 26 November 2026, Asia/Jakarta.

| Pemeriksaan | Hasil |
| --- | --- |
| Django system check | Lulus, tidak ada masalah konfigurasi aplikasi yang dilaporkan. |
| Pengujian perilaku backend | 21 skenario, mencakup akses, kuis, asesmen, unggahan, CMMS, HSE, KPI dan perubahan kata sandi. |
| TypeScript dan build Next.js | Lulus. |
| Uji HTTP frontend, reverse proxy dan Django | Lulus: halaman merespons 200, CSRF/login/logout, lingkup karyawan, dashboard admin, 53 kompetensi dan 53 kandidat materi. |
| Pemeriksaan dependensi npm produksi | npm audit melaporkan 0 kerentanan pada saat pemeriksaan. Hasil ini bukan audit keamanan menyeluruh. |
| Struktur docker-compose | YAML dapat dibaca dan memuat lima layanan. Container belum dijalankan karena Docker tidak tersedia pada lingkungan pengujian. |
| Pemeriksaan visual dengan peramban | Belum dilakukan. Mockup visual sebelumnya merupakan acuan desain, bukan tangkapan layar dari program ini. |

Uji HTTP menjalankan backend dan frontend sesungguhnya serta memeriksa pertukaran sesi melalui reverse proxy. Uji tersebut menemukan dan memperbaiki normalisasi garis miring pada rute API agar tidak terjadi pengalihan berulang.

Pengujian ini tidak mencakup beban banyak pengguna, konektor CMMS aktual, lingkungan server perusahaan, model AI, OCR, pemindaian malware, pemulihan cadangan, atau uji penerimaan pengguna. Fitur yang belum diimplementasikan dicantumkan pada README.

Jalankan ulang pengujian setelah perubahan versi dependensi, standar kompetensi, aturan penilaian, konfigurasi domain, dan integrasi sistem sumber.
