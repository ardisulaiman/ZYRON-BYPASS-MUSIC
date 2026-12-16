# ZYRON Studio

Aplikasi lokal untuk mengambil, mengemas, dan memublikasikan aset Roblox yang kamu miliki atau punya izin untuk digunakan. Memerlukan Node.js 20 atau lebih baru. Tidak ada paket tambahan.

## Menjalankan di Windows

1. Instal Node.js 20+ dari https://nodejs.org/ jika belum tersedia.
2. Ekstrak folder aplikasi, lalu klik dua kali `start.cmd`.
3. Buka http://127.0.0.1:3766 jika browser belum terbuka. Biarkan jendela terminal tetap berjalan.
4. Tutup terminal untuk menghentikan aplikasi.

Alternatif di terminal folder ini: `node server.js`.

## Penggunaan

- Tempel hingga 1.000 ID unik, URL Roblox, atau daftar Luau berbentuk `{"Nama", ID, "Jenis"}`. Referensi `rbxassetid://ID` juga dapat dibaca. Pilih **Ekstrak ID** untuk merapikan daftar tanpa menjalankan kode, atau **Ambil aset** untuk mengunduh.
- Unduhan publik memakai endpoint publik. Centang **Gunakan key juga untuk unduhan privat** untuk memakai Open Cloud dengan izin yang sesuai. Roblox dapat menolak aset yang tidak dapat diakses akun tersebut.
- **Unduh** menyimpan satu file. **Unduh ZIP** menyimpan semua hasil yang berhasil. Batas tiap file 20 MB dan total hasil sekitar 200 MB.
- Centang hasil dan pilih **Bungkus RBXMX** untuk menyimpan data mentah dalam StringValue `RawAssetBase64` di model XML Roblox. Ini wadah data, belum merekonstruksi objek asli secara otomatis.
- Untuk publish, isi API key, tipe dan ID creator, pilih tipe aset yang sesuai, centang hasil dan konfirmasi izin. Pilih **Publish terpilih**. Status operasi dipantau dan dapat dicek ulang.
- Format publish yang didukung aplikasi meliputi Audio, Image, Decal, Animation, dan Model sesuai ekstensi yang didukung Roblox. File yang terdeteksi sebagai .bin tidak bisa dipublish lewat aplikasi ini. Shirt dan Pants dapat diunduh sebagai data asli jika Roblox mengizinkan, tetapi alur publish khususnya belum tersedia.

## Keamanan dan batasan

API key tidak disimpan ke disk atau localStorage oleh aplikasi. Key dikirim dari halaman lokal ke server lokal dan ke endpoint resmi Roblox. Buat key dengan izin minimum untuk creator yang benar. Akses, moderasi, kuota, dan dukungan format ditentukan Roblox. Tidak semua aset dapat diunduh atau diunggah. Model dan animasi harus merupakan file yang valid; hasil unduhan tertentu mungkin memerlukan pemrosesan di Roblox Studio. Jangan membagikan key.

Jika koneksi putus saat publish, periksa Roblox terlebih dahulu sebelum mengulangi agar tidak membuat duplikat. Aplikasi berjalan hanya pada alamat loopback 127.0.0.1. ZYRON Studio adalah aplikasi lokal independen.

Dokumentasi API
- https://create.roblox.com/docs/cloud/guides/usage-assets
- https://create.roblox.com/docs/cloud/reference/features/assets
