# ZYRON Batch Audio

Aplikasi Windows untuk mengonversi audio yang berhak Anda gunakan dan mengunggahnya melalui Roblox Open Cloud.

## Instalasi

1. Instal Python 3.10+ untuk Windows.
2. Jalankan setup.bat untuk memasang dependensi lokal.
3. Buka start.bat.

## Penggunaan

- Tempel beberapa link YouTube, satu per baris. Judul akan dideteksi dan disingkat otomatis.
- Tambahkan beberapa file lokal melalui Tambah file. Klik dua kali judul untuk mengedit.
- Masukkan Creator ID dan API key Open Cloud dengan asset:write dan asset:read.
- Atur speed, amplifikasi, dan durasi. Tekan Convert & Upload Semua untuk meninjau konfirmasi.
- Opsional, aktifkan pemberian izin. Pilih User, Group, atau Universe dan isi ID target. Deteksi target juga menerima link profil/grup dan awalan player:123, community:123, atau universe:123.
- Untuk pemberian izin, API key memerlukan asset-permissions:write dan akses ke aset serta target. Universe ID berbeda dari Place ID. Hasil izin ditampilkan per item.

Deno dan yt-dlp digunakan untuk dukungan YouTube. Login browser bersifat opsional dan membaca cookie browser jika diaktifkan. API key hanya disimpan dalam memori. Roblox menentukan hasil moderasi, kuota, dan izin.

Gunakan hanya audio yang Anda buat atau yang boleh Anda unduh dan unggah.

## Lisensi

MIT. Lihat LICENSE.
