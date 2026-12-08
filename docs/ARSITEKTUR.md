# Arsitektur TERA

Browser berkomunikasi dengan Next.js pada port 3000. Rute `/api/` diteruskan ke Django pada port internal 8000. Django menggunakan sesi autentikasi HttpOnly dan perlindungan CSRF. Pengaturan akses berada pada backend, bukan hanya visibilitas menu.

PostgreSQL menyimpan akun, profil, standar, materi, pemetaan, kelas, penugasan, kuis, asesmen, catatan kompetensi, rencana pengembangan, HSE, KPI, WO serta jejak audit. SQLite hanya untuk penggunaan lokal tanpa Docker. Berkas dipisahkan dari data terstruktur pada volume privat yang hanya diakses melalui endpoint terautentikasi.

Pada Docker, unggahan diproses worker Celery melalui Redis. Teks PDF/DOCX/PPTX/TXT dibaca, lalu dibandingkan dengan nama dan kata kunci kompetensi. Usulan tidak mengubah standar maupun hasil kompetensi. Materi harus melalui peninjauan sebelum terbit.

Kelas memiliki materi dan kuis. Penugasan menyimpan materi yang telah dibaca, hasil kuis terbaik dan waktu selesai. Hanya peserta sendiri yang dapat mencatat kemajuan. Pengesahan kompetensi terjadi pada entitas asesmen terpisah dengan bukti, penilai, rubrik, tanggal serta masa tinjau.

Impor CMMS memerlukan NIK, lokasi dan kunci sumber yang eksplisit. Status WO tetap data sumber. Sistem tidak menyamakan closed/completed dengan mutu diterima, tidak mengisi data kosong sebagai nol, dan tidak menurunkan kompetensi dari satu kejadian pekerjaan.

Model awal: satu backend modular. Konektor API CMMS dapat ditambahkan tanpa mengubah alur kelas dan asesmen. Integrasi objek S3, model AI dan SSO merupakan titik pengembangan berikutnya, bukan layanan yang sudah terpasang.

Tabel `AssignmentHistory` mempertahankan perubahan jabatan/lokasi. Lingkup atasan pada pilot adalah bawahan langsung. Penugasan lintas shift dan lintas lokasi bertanggal memerlukan perluasan model sebelum digunakan pada struktur operasi kompleks.
