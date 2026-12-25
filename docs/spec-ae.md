# Spec AE: dari posisi sekarang sampai MS3

Dokumen ini untuk dua pembaca: **kamu yang belajar** dan **agen/tutor yang membantu**. Setiap tahap punya bagian "Konsep" dan "Coba dulu sendiri" supaya kamu paham sebelum ada kode yang ditulis.

Kode tidak harus mengikuti bentuk kode ML yang sudah ada. Yang wajib diikuti hanya **kontrak** (bentuk request/response yang dipakai FS) dan **aturan keras** di bawah. Struktur di dalam boleh dirombak kalau hasilnya lebih jelas.

## Sumber

| Hal | Sumber |
|---|---|
| Intent, routing, ambang, entitas | `../../fs/docs/rencana-teknis.md` §6.1–6.7 |
| Kontrak yang dipanggil Express | `rencana-teknis.md` Lampiran A.10, A.14, §5.4 (`/forecast`) |
| Keamanan Express ↔ FastAPI | `rencana-teknis.md` §3.2 K12 |
| Butir uji | `checklist-pengembangan.md`: MVP 4 & 8 (AE), MS1 3, MS2, MS3 2 |
| Cara Express memanggil kita | `fs/api/src/shared/mlClient/httpMlClient.js`, `mlClient.contract.test.js` |

## Aturan keras proyek

1. **Angka datang dari sistem.** LLM hanya merangkai kata. Setiap angka di jawaban LLM divalidasi dengan regex terhadap `konteks`. Gagal → template.
2. **Resep tidak pernah dikirim ke LLM atau RAG.**
3. **Data sintetis saja.** Tidak ada Excel asli, nomor HP, nama pelanggan asli, atau resep asli di repo maupun chat.
4. **Teks chat user tidak masuk log.** Teks selalu di body JSON, tidak pernah di URL.
5. **LLM tidak pernah menulis SQL, FastAPI tidak menyentuh database.** Data diambil Express dengan query terparameter, lalu dikirim sebagai `konteks`.
6. **API key hanya di `.env`** (sudah di `.gitignore`) dan secrets hosting. Tidak pernah di chat, kode, atau commit.
7. **Kontrak A.14 adalah janji ke FS.** Perubahan ditulis di A.14 dulu dan FS dikabari. Tidak diubah diam-diam di kode.

## Keputusan

| Hal | Keputusan | Tanggal |
|---|---|---|
| Penyedia LLM | **GLM** (lewat router) sebagai utama, Groq sebagai cadangan, timeout 8 detik. Rencana teknis §6.1 yang menyebut Gemini perlu disesuaikan | 20 Des 2026 |
| Pemilik pengenalan entitas | **AE**, lewat `POST /extract`. Express memanggil `/extract`, tidak membuat ulang logikanya. Mengubah §6.2c dan spec FS task A2 | 20 Des 2026 (usul, konfirmasi ke FS) |
| Model intent | SVM + `CalibratedClassifierCV`, `scikit-learn==1.6.1` dipin | sudah |
| Fuzzy produk/pemesan (B3–B4) | Spec bilang jarak ≤ 2 untuk kata ≥ 5 huruf. Dipakai **1 untuk 5–6 huruf, 2 untuk ≥ 7 huruf**, karena "pusing" berjarak 2 dari "puyang". Kata ≤ 4 huruf tidak pernah diperbaiki | 20 Des 2026 (keputusan AE) |
| `/explain` (D) | Request = data perkiraan (`produk, perkiraan, bawah, atas, mae?, tren?, faktor?`), tanpa konteks bebas, field asing ditolak 422, `bawah ≤ perkiraan ≤ atas`. Template dibuat dari request sendiri, jadi LLM gagal/lambat tetap 200 `template`; hanya kuota habis jadi 429. `tren` memakai bentuk `{arah, persen, label}` dari `GET /perkiraan` | 20 Des 2026 (usul, konfirmasi ke FS) |
| Field `konteks` per intent (K) | Field di luar daftar intent dibuang diam-diam (bukan 422), supaya Express yang mengirim sedikit lebih banyak tidak langsung gagal; angka dari field yang dibuang dianggap asing. Nomor telepon (kunci `hp/wa/telepon/kontak/phone` atau nilai berpola 08xx/628xx) → 422, sebab aturan keras melarangnya | 20 Des 2026 (keputusan AE) |
| Model `/forecast` (F) | AE menulis baseline sendiri karena DS belum menyerahkan fungsi. Angka tetap, tidak ditala: Holt α=0,5 β=0,2 redaman 0,9. Minimal 8 minggu selesai, kurang dari itu `data_kurang`. Minggu berjalan diabaikan; minggu tanpa pesanan di dalam rentang = 0 (beda dengan `/insight`, karena di sini tidak ada pesanan memang berarti 0 sachet). Kisaran = perkiraan ∓ 1,5 × MAE (MAE satu langkah mingguan × jumlah minggu), bukan interval statistik. Model dipilih satu untuk semua produk lewat total galat backtest; seri imbang dimenangkan MA-3 | 20 Des 2026 (keputusan AE, sementara) |
| RAG tanpa ChromaDB (L) | TF-IDF kata 1–2 + aturan cakupan ≥ 60% kata isi pertanyaan. Alasan: tanpa dependensi baru, tanpa jaringan/kunci, indeks dibangun saat start; embedding GLM belum dicek. Skor TF-IDF saja tidak memisahkan relevan dan tidak relevan pada dokumen sekecil ini. Ganti `build_index` bila dokumen asli membuatnya buruk. Pencarian dilakukan FastAPI bila `potongan` dari Express kosong; bila Express mengirim `potongan`, itu yang dipakai | 20 Des 2026 (keputusan AE) |
| Angka dalam kata (pengetatan validator) | Ditemukan lewat uji adversarial: "dua ribu lima ratus" atau "sembilan ribu" lolos validator karena tidak ada digit. Kini angka yang ditulis dengan kata (nol, dua sampai sembilan, sepuluh, sebelas, belas, puluh, ratus, ribu, juta, miliar, dan awalan se-) dicek sama seperti digit. "satu" sendirian tidak dihitung ("salah satu", "satu per satu"), "setengah" tidak dihitung. Akibatnya jawaban LLM yang menulis "empat pemesan" padahal konteks tidak memuat 4 jatuh ke template: sengaja ketat | 20 Des 2026 (keputusan AE) |
| Respons 422 | Tanpa `input` yang ditolak (bawaan FastAPI mengembalikannya: 1 MB untuk 20.001 baris, atau teks chat). Bentuk `{detail:[{loc,msg,type}]}` | 20 Des 2026 (keputusan AE) |
| Template `cara_sop` | Potongan panduan dibersihkan dari tanda markdown dan dipotong di akhir kalimat (300 huruf) | 20 Des 2026 (keputusan AE) |
| `/insight` (E) | Pola: `naik_beruntun`/`turun_beruntun` (≥ 3 kenaikan atau penurunan beruntun, perubahan ≥ 20% dan ≥ 10 sachet), `lonjakan`/`anjlok` (minggu terakhir ≥ 50% di atas/bawah rata-rata 4 minggu sebelumnya, ≥ 10 sachet, rata-rata ≠ 0). Satu pola per produk (yang terkuat), maksimal 3, urut menurut besar persen. Minggu yang memuat `today` tidak dihitung (belum selesai); data lebih tua dari 7 hari setelah minggu terakhir dianggap basi. **Minggu tanpa baris memutus rangkaian dan tidak ditebak sebagai 0**, jadi Express harus mengirim `qty: 0`. Batas angka ini keputusan AE, belum dibahas dengan tim. LLM menulis semua kalimat sekali jalan (baris bernomor), tiap baris dicek hanya terhadap angka polanya; satu baris salah → ulang sekali → semua template | 20 Des 2026 (usul, konfirmasi ke FS dan DS) |
| Tuning model intent (I) | Fitur (kata 1–2 + huruf 3–5), `class_weight=balanced`, C=1 dan ambang 0,70 / 0,60+0,15 **tidak diubah**: tidak ada kandidat lolos aturan +0,005 di 3 seed. **Diubah:** `document` ikut aturan kata asing < 40% (tanya balik 6,5% → 9,2%, akurasi dijawab 96,5% → 96,8%), lalu FS diberi tahu | 20 Des 2026 (keputusan AE) |
| Satu kata dari nama panjang (B3–B4) | "kencur" → Beras Kencur, "puyang" → Cabe Puyang bila hanya satu produk yang punya kata itu. Dua produk berbagi kata ("jahe") → `ambigu`. Kata umum (`asam`, `merah`, `hangat`, `bu`, `toko`) tidak pernah berdiri sendiri | 20 Des 2026 (keputusan AE) |
| Nama pemesan kembar (B4) | Area di teks menentukan pilihan; tanpa area atau area bukan milik mereka → `ambigu` | 20 Des 2026 (keputusan AE) |
| Bentuk `/extract` (B5–B6) | Usul bawaan dipakai karena FS belum menjawab: `jumlah` dan `periode` berupa list, `ambigu: [{jenis, kandidat[id]}]`, `label` periode ikut dikirim. **Belum dikonfirmasi FS** | 20 Des 2026 (usul) |
| Bentuk `/ask` (C) | `skor` opsional di request supaya response tetap sesuai A.10. Kuota → selalu 429. LLM lambat/gagal + `konteks` berisi → 200 template; `konteks` kosong → 504 (lambat) atau **502 AI_ERROR** (kode baru). `data_resep` dan `konteks` berisi kunci "resep" → 422. **Belum dikonfirmasi FS** | 20 Des 2026 (usul) |
| Validasi angka (C) | Ketat: pembulatan ("sekitar 2,3" untuk 2,25) dan jumlah yang dihitung LLM dianggap asing → template. Angka di kunci dan string `konteks` (tanggal, "30 hari") dianggap datang dari sistem. Penanda daftar "1." di awal baris diabaikan. Minus diabaikan | 20 Des 2026 (keputusan AE) |
| Template (C) | Generik ("label: nilai", maks 12 baris, 5 item per daftar) karena isi tiap field `konteks` belum disepakati dengan FS. Dirapikan per intent di Tahap K. Dijaga tes bahwa template tidak pernah memuat angka asing | 20 Des 2026 |
| Template menjawab pertanyaan (C) | Setelah uji di aplikasi online (LLM mati): template generik menampilkan semua field mentah. Kini baris `saran` dan `pesanan` bentuk Express dijawab langsung sesuai pertanyaan: satu racikan → "X perlu dibuat N sachet … Alasannya …", pertanyaan daftar → hanya yang Segera/Perlu, "kapan" → tanggal mulai dulu, "terbanyak" → pemesan dengan nilai pesanan terbesar. Pengaturan tidak ditampilkan. Angka turunan yang dibuat kode (bukan LLM): hari stok dibulatkan ke bawah seperti Beranda, jumlah nota dan total per pemesan. Bentuk lain tetap generik | 25 Des 2026 (keputusan AE) |
| Env `/ask` (C) | `LLM_FALLBACK_ENABLED=false` juga mematikan LLM untuk `/ask` (selalu template). Tes memakai `dependency_overrides[get_llm]`, tidak pernah memanggil LLM sungguhan | 20 Des 2026 |
| Batas yang diketahui (B3–B4) | "kunyit" sendiri bisa bahan atau produk; dibaca sebagai produk bila unik. Nama pemesan yang mirip kata biasa ("Toko Sehat") bisa salah cocok. "jahe merah" vs "jahe hangat" bergantung pada master dari FS | 20 Des 2026 |
| Ambang | Fallback LLM bila skor < 0,70 atau ≥ 40% kata asing. Policy `document`: skor ≥ 0,60 dan selisih ≥ 0,15 | sudah |

## Konvensi kode

- **Satu fungsi murni per tugas**: input → output, tanpa web, tanpa baca env, tanpa I/O. Kode FastAPI tipis: validasi, auth, panggil fungsi murni, kembalikan hasil.
- **File per topik**: `entities.py` (jumlah), `periods.py` (waktu), `products.py`, `customers.py`, lalu satu penggabung `extraction.py` (B5). Kamus alias dan konstanta di atas file, logika di bawah.
- **Tes dulu, bentuk tabel** (`pytest.mark.parametrize`: teks → hasil), selalu termasuk baris yang **harus tidak cocok**.
- **Nilai yang bergantung waktu jadi parameter** (`today`), tidak pernah `date.today()` di dalam fungsi.
- **Jangan menebak saat ambigu**: kembalikan `None` atau masukkan ke `ambigu[]`.
- **Input aneh tidak boleh menghasilkan 500**: panjang dibatasi Pydantic, kosong → 422.
- Indentasi 2 spasi, identifier Inggris, komentar menjelaskan "kenapa". `scratch_api.py` boleh memakai nama Indonesia untuk sekarang. Saat dipindah ke `main.py` (AE5), pilih satu gaya.
- Env dibaca sekali saat start, `load_dotenv()` sebelum apa pun membaca env, konfigurasi salah → gagal cepat dengan pesan jelas, dan ada tes subprocess-nya.
- Git: `git add` per nama file, tidak pernah `git add .`; commit kecil per fitur.

### Urutan kerja satu fitur

1. Cek **data** dulu (grep/hitung di dataset): seberapa sering muncul, ejaannya apa saja.
2. Tulis tes tabel, termasuk kasus yang harus tidak cocok.
3. Tulis fungsi murni sampai tes hijau.
4. Jalankan **seluruh** `pytest -q`, bukan hanya file baru.
5. Catat batas yang diketahui dan keputusan sendiri di tabel "Keputusan" milik tahap itu.
6. Baru sambungkan ke endpoint.
7. Commit kecil.

### Kriteria "siap diserahkan ke FS" untuk satu endpoint

- [ ] Kontrak JSON tertulis di A.14: field, tipe, contoh sukses, contoh error.
- [ ] Status 200, 401, 422 diuji; LLM lambat/gagal ditangani dengan fallback.
- [ ] Swagger `/docs` menampilkan contoh yang benar.
- [ ] Tes endpoint (TestClient) hijau **tanpa memanggil LLM** (LLM dimatikan atau diganti fake).
- [ ] Dokumentasi satu halaman: cara menjalankan, env, contoh `curl` dengan placeholder key.

---

## Posisi sekarang (20 Des 2026)

| Tahap | Isi | Status |
|---|---|---|
| **A** `/classify` | `scratch_api.py`, `classify_logic.py`, auth, 2 policy, tes | ✅ Selesai |
| **B** `/extract` | B1 jumlah ✅, B2 periode ✅ (77 tes), B3 produk ✅, B4 pemesan ✅, B5 gabung ✅, B6 endpoint ✅ (kode + tes jadi; **kontrak menunggu konfirmasi FS**) | ✅ Kode selesai |
| **C** `/ask` | Jawaban grounded: validasi angka, retry sekali, template, 429/504/502 (kode + tes jadi, 109 tes baru; **belum dicoba dengan LLM sungguhan, kontrak menunggu FS**) | ✅ Kode selesai |
| **D** `/explain` | `explain_logic.py` + `POST /explain`: pakai validasi angka dan retry dari C, template dari request sendiri (34 tes baru). **Belum dicoba dengan LLM sungguhan, kontrak menunggu FS (endpoint Express baru)** | ✅ Kode selesai |
| **E** `/insight` | `insight_patterns.py` (pola dipilih kode) + `insight_logic.py` + `POST /insight` (67 tes baru). **Belum dicoba dengan LLM sungguhan; kontrak dan bentuk agregat menunggu FS dan DS** | ✅ Kode selesai |
| **F** `/forecast` | `forecast_baseline.py` (`predict_baseline(orders, horizon_hari, model)`: MA-3 dan Holt teredam atas total mingguan, dipilih lewat backtest satu langkah) + `POST /forecast` sesuai §5.4 (41 tes baru). **Ini pengganti sementara dari AE; model DS menggantikannya tanpa mengubah `main.py`.** `/health.modelForecast` = `baseline-ma3-holt-v1` | ✅ Kode selesai (model sementara) |
| **G** Rapi dan siap deploy | `main.py` (ganti `scratch_api.py`), `/health` sesuai A.14, batas body 2 MB dan teks 500, `APP_ENV`, README. **Uji ujung ke ujung dengan FS belum** (repo FS tidak ada di sesi ini); deploy dan secret produksi dikerjakan manusia | ✅ Kode selesai |
| **H** README AE | Masalah, data (sintetis), preprocessing, tabel perbandingan 3 model + model terkalibrasi (F1 makro, latensi, ukuran, dari `evaluasi_model.py`), alasan SVM terkalibrasi, uji 26 pertanyaan luar konteks (`test_luar.py`), keterbatasan, cara menjalankan, contoh request/response. **Paragraf keterbatasan masih draf: tim perlu menulis ulang dengan kata sendiri** | ✅ Draf selesai |
| **I** Mutu model intent | `tuning_model.py`: class_weight, 8 n-gram, nilai C, confusion matrix, ambang dari data dev, uji awal bahasa Jawa. Hasil: pengaturan sekarang tetap (tidak ada yang lolos aturan +0,005 di semua seed); ambang tetap. Jalur `document` kini ikut aturan kata asing < 40% (lihat README, Tuning) | ✅ Selesai |
| **J** Swagger dan ketahanan | Semua endpoint punya ringkasan, deskripsi, contoh request dan response, dan error 401/413/422 (+429/502/504 bila ada). `test_openapi.py` (22 tes) memastikan contoh itu **benar**: contoh request diposting, hasilnya sama persis dengan contoh response (LLM palsu), dan contoh 401/413 sama dengan body asli. Kuota habis dan lambat sudah diuji per endpoint di tes API masing-masing. Production tetap menutup `/docs` | ✅ Selesai |
| **K** Routing per intent di `/ask` | `konteks_policy.py`: tiap intent hanya boleh membawa field-nya (§6.2c: produksi `saran/hitung/pengaturan`, perkiraan `perkiraan/faktor/polaPemesan`, bisnis `ringkasan/pesanan`, sop `potongan`); field lain dibuang sebelum prompt, template, sumber, dan cek angka. Prompt punya satu baris fokus per intent. `konteks` berisi nomor telepon atau kunci kontak → 422. **Memakai nama field dari §6.2c; isi di dalam tiap field masih generik sampai FS memastikan bentuknya.** Bagian RAG `cara_sop` ada di Tahap L | ✅ Kode selesai |
| **L** RAG panduan & SOP | `rag.py` (pemuat dokumen dengan penjaga resep, potong ±300 kata, TF-IDF, aturan cakupan kata) + `panduan/` (2 dokumen rumus asli) + `/ask` `cara_sop` mencari panduan bila `potongan` kosong; tidak ada potongan relevan → "belum tahu" tanpa LLM. **Dokumen "Cara mencoba" dan SOP belum ada; TF-IDF, bukan embedding/ChromaDB (keputusan di bawah); evaluasi dengan 2 dokumen lemah** | ✅ Mesin selesai, menunggu dokumen tim |
| **M** Bukti resep tidak bocor | Pemuat menolak jenis dan kata terlarang, server gagal start; tes untuk indeks, prompt, dan log; hasil di README | ✅ Selesai (berbasis kata) |
| **N** Bot Telegram | `telegram_bot.py` + `POST /telegram/webhook`: cek `secret_token`, hanya chat terdaftar, `/ringkas` dan `/tanya`, memanggil Express dengan `X-Bot-Key` dan `X-Telegram-Chat-Id`, balasan tetap bila Express gagal, tanpa pesan terjadwal, token dan teks tidak masuk log (61 tes). **Jalur Express `/bot/ringkas` dan `/bot/tanya` adalah usul AE dan belum ada; belum dicoba dengan Telegram sungguhan** | ✅ Kode selesai |

`pytest -q` terakhir: 710 passed, 2 xfailed. Tahap A sampai N sudah ter-commit di branch `claude/ae-extract-b3-b6`.

---

# MVP

## Tahap B. Ekstraksi entitas → `POST /extract`

**Sebelum B5, sepakati dengan FS:**
1. `jumlah`: satu angka + satuan, atau list? ("60 kg isi 5 gram per bungkus" punya dua jumlah)
2. `periode`: satu rentang atau list? (data punya "minggu ini dibanding minggu lalu")
3. Bentuk `ambigu[]`.
4. Apakah `label` periode ikut disimpan ke `ai_riwayat.filter`?
5. Aturan minggu Senin–Minggu, "N bulan terakhir" selaras kalender, bulan tanpa tahun = tahun ini, "depan" = rentang vs "lagi" = satu unit.

Usul bawaan kalau FS tidak menjawab: `jumlah` dan `periode` berupa **list** (yang pertama dipakai Express, sisanya untuk perbandingan nanti), `ambigu: [{ jenis: "produk", kandidat: ["AL", "KA"] }]`, `label` ikut disimpan.

### B3. Produk (`products.py`)
- **Kerjakan:** cek data dulu: bagaimana produk disebut di `intent_dataset.csv` (singkatan, typo, dua nama sekaligus). Lalu alias per produk + fuzzy ke daftar **master yang datang dari input** (tidak hard-coded): edit distance ≤ 2 hanya untuk kata ≥ 5 huruf. Dua kandidat nyaris sama → `ambigu`.
- **Konsep:** kenapa daftar master dikirim dari luar (produk bisa ditambah admin tanpa deploy ulang AE); kenapa fuzzy dibatasi untuk kata panjang.
- **Coba dulu sendiri:** hitung dengan grep berapa kali tiap nama produk muncul beserta variasinya. Tulis 10 baris tes sebelum menulis fungsi.
- **Ingat:** dataset sebagian besar buatan GPT, jadi variasi ejaannya cerminan imajinasi generator, bukan user asli.

### B4. Pemesan dan wilayah (`customers.py`)
- Pola sama dengan B3. Nama pemesan **tidak** disimpan atau dicetak di log.

### B5. Gabung (`extraction.py`)
- `extract(text, today, master) -> { produk, pemesan, periode, jumlah, ambigu }`. Tes gabungan untuk kalimat berisi beberapa entitas sekaligus.

### B6. `POST /extract`
- Request: `{ text, today, master: { produk: [{id, nama, alias[]}], pemesan: [{id, nama, area}] } }`. Body JSON, `X-Internal-Key`, teks tidak masuk log.
- **Tulis kontraknya di A.14** dan kabari FS bahwa task A2 di `spec-ms2-ms3.md` sekarang cukup memanggil endpoint ini.
- **Selesai bila:** tes tiap modul, tes gabungan, dan tes endpoint hijau; kalimat sintetis lewat Swagger memberi hasil masuk akal.

## Tahap C. `POST /ask` ⭐ inti AE (≈2× Tahap A)

**Alur keseluruhan** (FastAPI hanya mengerjakan langkah 5–7):
```
1 Express → /classify   2 Express → /extract   3 Express ambil data (SQL)
4 Express susun konteks  5 FastAPI: LLM merangkai kalimat
6 FastAPI: validasi angka 7 FastAPI: gagal → template
```

- **Sumber:** A.10 (kontrak internal), §6.5 (prompt), §6.2c (field konteks per intent), §6.2a (resep)
- **Kerjakan:**
  1. Request `{ pertanyaan, halaman, intent, konteks }`. Intent sudah dikirim Express, jadi **jangan klasifikasi ulang**.
  2. `luar` → teks tolak tetap dari A.10, tanpa LLM. `data_resep` → `422` (resep dijawab Express dan tidak pernah sampai ke sini).
  3. Prompt: system (peran, bahasa santai-sopan, dilarang membuat angka di luar KONTEKS, wajib sebut sumber, maks 4 kalimat + poin) + 3–4 contoh few-shot bergaya mockup.
  4. **Validasi angka** (fungsi murni `find_foreign_numbers(answer, konteks) -> list`): ambil semua angka dari jawaban dan dari konteks, normalisasi (`3.000` = `3000`, `2,5` = `2.5`), kembalikan angka yang tidak ada di konteks. Tes dengan angka yang ditambah, diubah, dan dihilangkan.
  5. Ada angka asing → coba sekali lagi dengan peringatan, lalu turun ke **template** per intent → `status: "template"`.
  6. LLM kuota habis → `429 {"error":{"code":"AI_QUOTA"}}`; lambat → `504 AI_TIMEOUT`, kecuali template bisa dipakai (lalu tetap `200`).
- **Konsep:** grounding vs halusinasi; kenapa validasi di kode lebih bisa dipercaya daripada larangan di prompt; few-shot; timeout dan fallback.
- **Coba dulu sendiri:** tulis prompt system versimu di kertas sebelum melihat contoh. Buat 5 konteks JSON kecil, panggil LLM manual: berapa kali LLM menambah angka sendiri?
- **Risiko yang perlu dipantau:** model terlalu yakin ("gimana stok?" → `cara_sop` 0,997). Pertimbangkan kalibrasi/ambang saat menguji alur ujung ke ujung.
- **Selesai bila:** tes dengan LLM palsu mencakup jawaban benar, angka asing → template, LLM error → template, kuota → 429, lambat → 504, `luar` tanpa LLM. Tes tidak memanggil LLM sungguhan.

## Tahap F. `POST /forecast` (bungkus model DS)
- **Sumber:** §5.4, §5.2; checklist MVP 4 (AE: layanan perkiraan)
- **Koordinasi:** model milik DS. Minta fungsi Python `predict_baseline(orders, horizon_hari)` (MA-3 + Holt) atau pakai notebook DS sebagai acuan. AE hanya membungkus.
- **Kerjakan:** validasi Pydantic, produk dengan riwayat kurang → `perkiraan: null, status: "data_kurang"`, `orders` kosong → `422`. Respons persis §5.4 (`snake_case`; Express yang mengubah ke camelCase).
- **Konsep:** model dimuat sekali saat start, bukan per request.
- **Bisa ditunda** kalau DS belum siap: FS sudah punya mock, jadi aplikasi tetap jalan.

## Tahap G. Rapi dan siap deploy (bagian membosankan, boleh "buatin aja")
- Pindahkan `scratch_api.py` → `main.py` (pilih satu gaya nama). `GET /health` → `{ ok, modelIntent, modelForecast }` sesuai A.14. Batas body 2 MB dan teks 500 karakter (Express juga membatasi 500). `docs_url=None` saat `APP_ENV=production`.
- Env: FS mengirim header `X-Internal-Key` dengan nilai dari `ML_INTERNAL_KEY`. Di sisi AE nama env boleh tetap `INTERNAL_API_KEY`, asal **nilainya sama** dan tertulis di README kedua repo.
- Start command `uvicorn main:app --host 0.0.0.0 --port $PORT`, daftar env di README.
- Uji ujung ke ujung: jalankan FastAPI lokal, jalankan FS dengan `ML_URL` ke sana dan `ML_MOCK_SKENARIO` kosong. Satu pertanyaan per intent di Tanya AI harus menjawab. Jalankan juga `fs/api` `mlClient.contract.test.js` ke FastAPI lokal.
- **Jangan** deploy atau mengisi secret produksi. Itu dikerjakan manusia.

## Tahap H. README AE
- Isi wajib (checklist Gen AI main): masalah, sumber data (+ label sintetis), preprocessing, **tabel perbandingan ≥2 model** (F1 makro, latensi, ukuran), alasan memilih SVM terkalibrasi, uji ≥10 pertanyaan di luar konteks, keterbatasan, cara menjalankan, contoh request/response.
- **Paragraf keterbatasan ditulis sendiri** (boleh dirapikan agen): juri pasti menanyakannya, terutama soal dataset buatan GPT.

**MVP AE selesai bila:** semua item Gen AI main di checklist tercentang, dan Tanya AI di web menjawab lewat FastAPI asli.

---

# MS1: kualitas model dan dua endpoint penjelas

## Tahap D. `POST /explain` (teringan)
- **Gunanya:** tombol "Kenapa angkanya segini?" di halaman Perkiraan. Input satu hasil perkiraan (perkiraan, kisaran, MAE, tren, faktor), output 2–3 kalimat.
- **Kontrak usul** (tulis ke A.14, konfirmasi ke FS): `{ produk, perkiraan, bawah, atas, mae, tren, faktor[] }` → `{ penjelasan, sumber, status: "ok"|"template" }`.
- Memakai **validasi angka dan template dari Tahap C**, tidak dibuat ulang.
- **Koordinasi FS:** endpoint Express baru, misalnya `GET /perkiraan/:produkId/penjelasan`. Belum ada di spec FS, jadi perlu ditambah sebagai task FS MS1/MS2.

## Tahap E. `POST /insight` (sedang–berat)
- **Gunanya:** ringkasan pola di Beranda atau Laporan ("Pesanan Kunyit Asam naik 3 minggu berturut-turut").
- **Pemilihan pola dikerjakan kode, bukan LLM.** Express mengirim data agregat (per minggu per produk). Fungsi murni AE mencari pola (naik/turun beruntun, lonjakan dibanding rata-rata) dan mengurutkannya. LLM hanya mengubah 1–3 pola teratas menjadi kalimat. Validasi angka tetap berlaku.
- **Hati-hati data kecil:** pola dari < 4 titik data tidak dilaporkan.
- **Kontrak usul:** `{ agregat: [{ minggu, produkId, qty }], today }` → `{ insight: [{ teks, pola, angka: {...} }], status }`.
- **Koordinasi FS dan DS:** butuh endpoint Express baru dan kesepakatan bentuk agregat dengan DS.

## Tahap I. Kualitas model intent
- **Kerjakan di notebook:** cek keseimbangan kelas; `class_weight='balanced'` vs tidak; tuning `C` dan n-gram (kata 1–2, karakter 3–5); augmentasi **hanya di data latih** setelah split. Setiap perubahan dicatat di README (sebelum/sesudah, F1 makro, confusion matrix).
- Uji ≥10 pertanyaan di luar konteks sebagai tes otomatis. Setel ulang ambang dari kurva skor di **data dev**, bukan data uji. Catat % yang memicu tanya balik.
- **Putuskan:** policy `document` tidak melihat rasio kata asing, jadi kalimat Jawa bisa dijawab model dengan skor ±0,63.
- **Konsep:** kebocoran data, F1 makro vs akurasi, overfitting saat tuning di data uji.
- **Coba dulu sendiri:** tebak kelas mana yang paling sering tertukar sebelum melihat confusion matrix.

## Tahap J. Swagger dan ketahanan
- Contoh request/response di setiap endpoint, deskripsi error, uji kuota habis dan lambat dengan LLM palsu.

---

# MS2: routing dan RAG

## Tahap K. Routing per intent di `/ask`
- Satu penyusun prompt per intent (`data_produksi`, `data_perkiraan`, `data_bisnis`, `cara_sop`), karena bentuk konteksnya berbeda. `cara_sop` memanggil RAG.

## Tahap L. RAG panduan & SOP ⭐ puncak AE
- **Sumber:** §6.6; checklist MS2 2
- **Kerjakan:**
  1. Dokumen yang **diizinkan** saja: halaman Cara mencoba, SOP produksi & penyimpanan, penjelasan rumus. **Tanpa resep.**
  2. Potong ±400 token, overlap 50, metadata judul.
  3. Embedding + ChromaDB. Render free menghapus disk saat restart, jadi indeks **dibangun ulang saat start** (dokumennya kecil).
  4. **Evaluasi retrieval dulu** (apakah potongan yang benar masuk top-3?) sebelum disambung ke LLM.
  5. Jawab hanya dari potongan, wajib sebut judul. Tidak ada potongan relevan → "belum tahu".
- **Penyedia embedding:** diputuskan saat tahap ini dimulai. Cek dulu apakah GLM menyediakan embedding; kalau tidak, model lokal kecil (`multilingual-e5-small`) juga bisa.
- **Coba dulu sendiri:** versi 30 baris tanpa ChromaDB: embedding 5 paragraf, cosine similarity dengan numpy, ambil yang tertinggi.
- **Selesai bila:** tes untuk jawaban yang ada, tidak ada, dan kurang jelas di dokumen; tes bahwa tidak ada isi resep di indeks.

## Tahap M. Bukti resep tidak bocor
- Tes: tidak ada nama bahan atau takaran resep di dokumen RAG, di prompt mana pun, dan di log. Hasilnya ditulis di README.

---

# MS3: kalau waktu cukup

## Tahap N. Bot Telegram
- **Sumber:** §3.2 K13; checklist MS3 2; spec FS task B4 (pintu masuk Express)
- Hanya membalas `chat_id` di `TELEGRAM_ALLOWED_CHAT_IDS`; webhook memakai `secret_token` yang dicek di header; memanggil **Express** (bukan database) dengan `X-Bot-Key` dan `X-Telegram-Chat-Id`. Perintah `/ringkas` dan `/tanya <teks>`. Tidak ada pesan terjadwal tanpa kesepakatan tim.

## Opsional
- Aturan agar pertanyaan umum yang menyebut jahe/kunyit tetapi bukan soal Boja tetap `luar` (evaluasi hanya di data dev).
- Data bahasa Jawa, skrip latih ulang, perbandingan dengan IndoBERT.
- Periode yang belum ditangani: awal/akhir bulan, "tanggal 20 bulan ini", "dari X sampai Y", Ramadan/lebaran, "1,5 bulan".

---

## Urutan

```
MVP:  commit A+B1–B2 → B3 → B4 → B5 → B6 → C → F (butuh DS) → G → H
MS1:  D → I → J → E (butuh FS + DS)
MS2:  K → L → M
MS3:  N (butuh FS B4)
```

F bisa dipindah ke belakang kalau DS belum siap.

## Yang harus disampaikan ke tim lain

Daftar pertanyaan bernomor yang siap dikirim: `docs/pertanyaan-untuk-tim.md`.

| Ke | Isi | Sebelum tahap |
|---|---|---|
| FS | Pengenalan entitas dipegang AE lewat `/extract`; jawaban 5 pertanyaan kontrak Tahap B | B5 |
| FS | Kontrak `/explain` dan `/insight` + endpoint Express baru | D, E |
| DS | Fungsi baseline untuk `/forecast`; bentuk data agregat untuk `/insight` | F, E |
| Tim | Penyedia LLM = GLM; ubah §6.1 rencana teknis | C |

---

## Prompt untuk tutor/agen

Jalankan agen dari folder `ae/jamu-intent`. Ganti `<TAHAP>` dengan kode tahap (mis. `B3`, `C`).

### Mode A: Tutor (bawaan; kamu menulis semua kode)

```
Kamu TUTOR-ku, bukan penulis kode. Bahasa Indonesia santai (gw/lu). Tahap: <TAHAP> di docs/spec-ae.md.

Baca docs/spec-ae.md (terutama Aturan keras, Keputusan, Konvensi kode, Urutan kerja satu fitur) dan sumber yang ditunjuk tahap itu.

Cara kerja:
1. Satu langkah kecil per giliran: jelaskan SATU konsep pendek dengan contoh sehari-hari, lalu beri satu tugas kecil yang bisa kucek sendiri. Aku mengetik, menjalankan, lalu melapor.
2. Jangan beri kode jadi. Urutannya: petunjuk arah → petunjuk lebih jelas → jawaban penuh hanya kalau aku minta. "buatin aja" berarti izin untuk bagian itu saja.
3. Kalau menyuruh mengubah sesuatu, harus persis: file mana, teks lama → teks baru.
4. Kode darimu harus sudah dites dan ditampilkan di chat.
5. Kalau aku bilang "nyangkut", mulai dengan pertanyaan balik, bukan solusi.
6. Jangan minta atau terima API key. Kalau aku tidak sengaja menempelnya, ingatkan untuk rotate.
7. Di akhir tahap: rangkum yang kupelajari dalam 3–4 kalimat + 1–2 latihan opsional, dan tabel keputusan yang perlu dicek FS/DS.

Mulai dengan meringkas posisi tahap ini dalam 3 kalimat, tanya apakah `pytest -q` masih hijau, lalu langkah 1 dari "Urutan kerja satu fitur" (cek data).
```

### Mode B: Pasangan (agen menulis kerangka dan tes, kamu menulis inti)

```
Tahap: <TAHAP> di docs/spec-ae.md. Kita kerja berpasangan.

Baca docs/spec-ae.md dan sumber yang ditunjuk tahap itu. Lalu:
1. Jelaskan singkat (maks 10 baris) apa yang dibangun dan kenapa.
2. Tulis tes pytest tabel (termasuk kasus yang harus tidak cocok) untuk semua butir "Selesai bila"; pastikan gagal. Tes tidak boleh memanggil LLM atau API luar sungguhan.
3. Buat kerangka file dan fungsi (signature + docstring). Fungsi INTI diisi `raise NotImplementedError("Giliranmu: <petunjuk satu kalimat>")`. Wiring FastAPI dan konfigurasi boleh kamu isi.
4. Sebutkan fungsi yang harus kuisi, urutannya, dan perintah tesnya. Lalu tunggu.
5. Saat aku bilang "review": jalankan seluruh pytest -q, jelaskan kenapa yang gagal itu gagal, beri masukan tanpa langsung memperbaiki.
Ikuti Konvensi kode di spec. Jangan commit; aku yang commit sendiri.
```

### Mode C: Otomatis (bagian membosankan; kamu belajar dari hasilnya)

```
Tahap: <TAHAP> di docs/spec-ae.md.

Baca docs/spec-ae.md dan sumber yang ditunjuk. Kerjakan sampai semua butir "Selesai bila" terpenuhi: tes dulu, pastikan gagal, implementasi, seluruh pytest -q hijau. Tes tidak memanggil LLM atau API luar sungguhan. Jangan ubah kontrak A.14 tanpa menuliskan alasannya. Jangan deploy, jangan isi secret, jangan commit.

Setelah selesai:
1. Jelaskan perubahan per file dalam 1–2 kalimat.
2. Tunjukkan satu bagian kode paling penting dan jelaskan baris per baris.
3. Beri 3 pertanyaan cek pemahaman; jangan beri jawabannya sampai aku menjawab.
```
