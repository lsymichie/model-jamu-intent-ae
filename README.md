---
title: Boja AE
sdk: docker
app_port: 7860
pinned: false
---

# Boja AE: layanan FastAPI untuk Tanya AI

Layanan internal yang dipanggil Express (repo FS), tidak pernah langsung oleh browser. Isinya:

| Endpoint | Fungsi |
|---|---|
| `GET /health` | Cek hidup. Tanpa kunci |
| `POST /classify` | Intent sebuah chat (model SVM terkalibrasi, LLM bila ragu) |
| `POST /extract` | Produk, pemesan, periode, dan jumlah dari sebuah chat |
| `POST /ask` | Jawaban dari data yang dikirim Express; angka dicek kode, bukan prompt. Intent `cara_sop` menjawab dari panduan (RAG) |
| `POST /explain` | "Kenapa angkanya segini?" untuk satu perkiraan |
| `POST /insight` | Ringkasan pola pesanan mingguan (pola dipilih kode, LLM hanya menulis kalimat) |
| `POST /telegram/webhook` | Bot Telegram (opsional, mati bila env tidak diisi): `/ringkas` dan `/tanya <teks>`, hanya untuk chat terdaftar; jawaban datang dari Express |
| `POST /forecast` | Perkiraan pesanan per produk (baseline MA-3 + Holt; pengganti sementara sampai model DS siap) |

Kontrak lengkap ada di `docs/rencana-teknis.md` (A.10 dan A.14). Aturan proyek ada di `docs/spec-ae.md`.
Contoh request dan response tiap endpoint ada di Swagger (`/docs`, hanya di mode development).

Bagian pertama README ini (Masalah sampai Keterbatasan) menjelaskan model intent. Cara menjalankan layanan ada setelahnya.

## Kesesuaian dengan checklist Asah (jalur Gen AI)

Dicocokkan dengan `docs/checklist_umkm_asah_terstruktur.csv`. Status: **Selesai** (ada dan bisa dicek), **Sebagian** (ada, tapi ada batasan yang ditulis), **Menunggu** (bergantung orang lain atau deploy).

| Butir checklist | Status | Di mana |
|---|---|---|
| **Main:** permasalahan dijelaskan di README | Selesai | Bagian Masalah |
| **Main:** model disesuaikan dengan data dari tim DS | Selesai | Bagian Data (`intent_dataset.csv`, 3.015 kalimat) |
| **Main:** preprocessing sebelum masuk model | Selesai | Bagian Preprocessing |
| **Main:** sumber data, library, dan API dicantumkan | Selesai | Bagian Sumber dan teknologi |
| **Main:** fitur generatif dengan API model proprietary | Sebagian | `/ask`, `/explain`, `/insight` lewat GLM (router) dan Gemini; belum diuji dengan key asli |
| **Main:** perbandingan minimal 2 model, tabel dan alasan | Selesai | Bagian Model dan perbandingan (3 model) |
| **Main:** REST API FastAPI diakses online oleh backend | Menunggu | Kode siap; alamat online dan uji dengan Express menunggu deploy |
| **Side:** keseimbangan kelas diperiksa dan ditangani | Selesai | Bagian Data (`data_resep` paling sedikit, `class_weight="balanced"`) |
| **Side:** peningkatan kinerja dan pengaruhnya | Selesai | Bagian Tuning dan hasilnya (tidak ada kandidat yang lolos, hasilnya ditulis) |
| **Side:** uji dengan data uji tersisih dan F1 | Selesai | Bagian Model dan perbandingan (F1 makro dan per kelas) |
| **Side:** model tambahan (mis. sentimen) | Tidak dikerjakan | Di luar cakupan AE |
| **Side:** RAG (generation, embedding, vector database) | Sebagian | Ada RAG panduan, tetapi memakai TF-IDF, bukan embedding dan vector database (alasan di bagian Panduan) |
| **Side:** model intent minimal 4 kelas untuk mengarahkan alur | Selesai | 6 intent, rute per intent di `/ask` |
| **Side:** prompt terstruktur (template, few-shot) | Selesai | `prompts.py` |
| **Side:** menolak di luar konteks, uji minimal 10 pertanyaan | Selesai | Bagian Uji pertanyaan di luar konteks (26 pertanyaan) |
| **Side:** kontrak API disepakati dengan FS | Menunggu | Usulan di `docs/rencana-teknis.md` A.14; jawaban FS di `docs/pertanyaan-untuk-tim.md` |
| **Side:** input tidak valid, API lambat atau kuota habis | Selesai | 422 tanpa echo input, 429, 504/502, jawaban template; diuji dengan LLM palsu |
| **Side:** kanal Telegram atau WhatsApp | Sebagian | Bot Telegram ada; jalur Express `/bot/*` belum ada |
| **Side:** dokumentasi API yang bisa dicoba (Swagger) | Selesai | `/docs` (bagian Deploy menjelaskan mode development) |

## Sumber dan teknologi yang dipakai

| Item | Dipakai untuk | Asal |
|---|---|---|
| `data/intent_dataset.csv` | Melatih dan menguji model intent | Sintetis: GPT, ditulis tim, augmentasi (kolom `sumber`) |
| `data/dummy_bulanan.csv` | Perbandingan perkiraan bulanan | Sintetis, dibuat `forecast_bulanan.py`, berlabel DUMMY |
| Kamus slang (`kamus_alay.csv`) | Preprocessing | [Kamus Alay, okkyibrohim](https://github.com/okkyibrohim/id-multi-label-hate-speech-and-abusive-language-detection), disesuaikan tim. Lisensi belum dicek tim |
| Daftar kata valid (`kata_valid.txt`) | Preprocessing | [Kumpulan kata KBBI, damzaky](https://github.com/damzaky/kumpulan-kata-bahasa-indonesia-KBBI), disesuaikan tim. Lisensi belum dicek tim |
| Stopword (`stopwords.txt`) | Preprocessing | Disusun tim dengan bantuan AI generatif (rincian di notebook) |
| scikit-learn 1.6.1, pandas, joblib | TF-IDF, SVM, Logistic Regression, Naive Bayes, evaluasi | Library sumber terbuka (`requirements.txt`) |
| RapidFuzz | Pencocokan nama yang salah ketik | Library sumber terbuka |
| FastAPI, Pydantic, uvicorn, httpx | Layanan REST dan Swagger | Library sumber terbuka |
| GLM (router.ariaseta.com), Gemini, Groq (Llama 3.1) | Merangkai kalimat jawaban dan cadangan klasifikasi | API pihak ketiga, key hanya di `.env` atau secrets hosting |
| Project Plan Asah (tim A26-CS232) | Aturan jawaban, daftar tugas, draf dua dokumen panduan | Dokumen tim |

Tidak ada data klien, resep, nomor telepon, atau nama pelanggan asli di repo ini.

## Masalah

Admin Boja bertanya lewat chat dengan bahasa sehari-hari ("brp stok kunyit asam", "omzet bulan lalu", "cara benerin nota yg salah ketik"). Sistem harus tahu **maksud** tiap pertanyaan (*intent*) sebelum mengambil data yang tepat, menolak pertanyaan yang tidak ada hubungannya dengan Boja, dan tidak membiarkan LLM mengarang angka.

Enam intent: `data_produksi`, `data_perkiraan`, `data_bisnis`, `data_resep`, `cara_sop`, dan `luar`. Model ini hanya memilih jalur. Data diambil Express, jawaban dirangkai LLM, dan angkanya diperiksa kode (lihat "Aturan yang dijaga kode").

## Data

**Seluruh data sintetis.** Tidak ada chat pengguna asli, resep asli, nomor telepon, atau nama pelanggan asli di repo ini.

| | |
|---|---|
| File | `data/intent_dataset.csv`, 3.015 kalimat berlabel |
| Per intent | `data_perkiraan` 562, `data_bisnis` 562, `luar` 561, `data_produksi` 561, `cara_sop` 560, `data_resep` 209 |
| Asal kalimat | GPT 1.630, ditulis tim 1.055, augmentasi 330 (kolom `sumber`) |
| Panjang | median 8 kata, 95% tidak lebih dari 13 kata, terpanjang 20 kata |
| Pengelompokan | kolom `induk_id`: parafrase dari satu kalimat induk selalu berada di sisi yang sama (latih atau uji), supaya kalimat yang nyaris kembar tidak bocor ke data uji |

Kalimat `data_resep` paling sedikit, jadi model dilatih dengan `class_weight="balanced"` dan dinilai dengan F1 makro, bukan akurasi. Kamus slang, daftar kata valid, dan stopword disusun tim dengan bantuan AI generatif dari sumber terbuka (rincian di notebook, bagian "Dataset yang digunakan").

## Preprocessing

`preprocessing.py` dipakai sama persis oleh notebook dan layanan ini. Urutannya:

1. Membuang noise dan merapikan format (angka dan satuan yang menempel, mis. `3rb`).
2. Mengunci frasa agar tidak terpecah.
3. Menyeragamkan tiap kata: kamus slang, huruf yang diulang-ulang, dan koreksi salah ketik dengan `rapidfuzz`.
4. Membuang stopword.

Hasilnya diubah menjadi fitur TF-IDF: kata tunggal dan pasangan dua kata, ditambah potongan 3 sampai 5 huruf (`char_wb`) agar variasi ejaan tetap berbagi fitur.

## Model dan perbandingan

Data dibagi 80/20 dengan `StratifiedGroupKFold` (kelompok = `induk_id`, `random_state=42`): 2.400 kalimat latih (setelah membuang duplikat teks bersih) dan 604 kalimat uji, tanpa satu pun kelompok yang muncul di keduanya. F1 makro CV memakai 5 fold dengan pembagian yang sama pada data latih.

| Model | F1 makro CV (5-fold) | F1 makro uji | Akurasi uji | Latensi median (ms) | Latensi p95 (ms) | Ukuran (KB) |
|---|---|---|---|---|---|---|
| Naive Bayes (ComplementNB) | 0,856 ± 0,017 | 0,894 | 0,906 | 1,31 | 1,45 | 3.122 |
| Logistic Regression (balanced) | 0,914 ± 0,003 | 0,934 | 0,937 | 0,97 | 1,07 | 1.729 |
| Linear SVM (balanced, C=1) | **0,936 ± 0,009** | **0,944** | **0,947** | **0,72** | **0,87** | 1.728 |
| Linear SVM + kalibrasi (`model_intent.joblib`, **dipakai**) | - | 0,942 | 0,945 | 1,41 | 1,64 | 1.824 |

- Latensi = satu kalimat per panggilan (vektorisasi + prediksi), median dan persentil ke-95 dari 300 kalimat uji dalam 3 putaran. Diukur di container 4 inti x86_64, Python 3.13, scikit-learn 1.6.1. Angka ini bergantung mesin dan tidak mencakup LLM cadangan. Preprocessing menambah sekitar 0,01 ms.
- Naive Bayes di sini adalah varian `ComplementNB`. `MultinomialNB` biasa lebih buruk lagi (F1 makro CV 0,758, recall `data_resep` 0,208). Rincian penanganan imbalance ada di notebook, bagian 7.2.
- Tuning `C` Linear SVM pada 0,1 sampai 5: F1 makro CV 0,919 sampai 0,936, terbaik di `C=1` (bawaan). Hasilnya stabil untuk `C` 0,5 sampai 5.
- Semua angka bisa diulang: `python evaluasi_model.py`. Angka CV dan uji sama dengan yang tercetak di notebook.

**Kenapa Linear SVM terkalibrasi.**
- F1 makro CV tertinggi dari tiga algoritma (0,936 lawan 0,914 dan 0,856), dan hasil uji sejalan (0,944), jadi tidak ada tanda overfitting.
- Paling cepat dan paling kecil di antara model yang akurat.
- `LinearSVC` tidak menghasilkan peluang, padahal aturan routing butuh skor (ambang 0,70, dan aturan dokumen 0,60 dengan selisih 0,15). Karena itu dibungkus `CalibratedClassifierCV` yang dilatih dengan pembagian berkelompok yang sama. Harganya kecil: F1 makro uji 0,944 menjadi 0,942, latensi 0,72 menjadi 1,41 ms.
- Logistic Regression sudah punya peluang bawaan, tetapi F1 makro-nya lebih rendah (0,914) dan recall `data_resep` pada CV lebih rendah dari SVM.

**Per intent pada data uji** (model SVM sebelum kalibrasi, dari notebook): F1 0,918 sampai 0,967. Terendah `data_resep` (F1 0,918, recall 0,886). Pertukaran terbanyak: `data_bisnis` dan `data_perkiraan` (6 kalimat, dua arah), lalu `cara_sop` yang dibaca sebagai `data_bisnis` (5 kalimat).

**Kapan LLM dipakai.** Model menjawab sendiri bila skor tertinggi minimal 0,70 **dan** kurang dari 40% katanya asing. Selain itu kalimat diteruskan ke LLM (GLM, cadangan Groq, batas waktu 8 detik). Bila LLM juga gagal, sistem menanyakan balik. Pada CV data latih, 88,9% kalimat dijawab model dengan akurasi 97,6% dan 11,1% diteruskan. Pada data uji (602 kalimat, 2 contoh prompt dikeluarkan), 65 kalimat (10,8%) diteruskan ke LLM; pada kalimat itu akurasi naik dari 69,2% (model saja) menjadi 78,5%, dan pada seluruh data uji akurasi 0,945 menjadi 0,955 serta F1 makro 0,942 menjadi 0,953. Hasil LLM ini diukur di notebook dengan kunci API sungguhan; tes otomatis tidak memanggil LLM.

## Tuning dan hasilnya

Semua dijalankan oleh `tuning_model.py`. Aturan dicatat sebelum angka dilihat: pengaturan fitur baru dipakai hanya bila F1 makro rata-rata 3 seed (42, 7, 2024) naik minimal 0,005 **dan** naik di setiap seed. Tuning memakai CV berkelompok pada data latih saja (2.400 kalimat, kelompok `induk_id`). Data uji dibuka sekali, di akhir.

| Yang dicoba | Hasil (F1 makro CV) | Keputusan |
|---|---|---|
| `class_weight` tanpa vs `balanced` | 0,932 vs 0,932 (recall `data_resep` 0,909 vs 0,921) | tetap `balanced` |
| 8 konfigurasi n-gram (kata 1 / 1-2 / 1-3, huruf 2-4 / 3-5 / 3-6 / 4-6, dan hanya salah satunya) | sekarang 0,932; terbaik lain 0,932 (huruf 3-6); kata 1-2 saja 0,905 | **tidak diganti**, tidak ada yang lolos aturan |
| C = 0,1 / 0,5 / 1 / 2 / 5 | 0,915 / 0,929 / 0,932 / 0,932 / 0,932 | tetap C = 1 |

Jadi tuning tidak menaikkan skor: pengaturan sekarang sudah di dataran atas, dan angka akhir (F1 makro uji 0,942) tidak berubah.

**Confusion matrix** (prediksi out-of-fold data latih, seed 42, F1 makro 0,937). Pertukaran terbesar: `luar` dibaca `cara_sop` 22 kalimat, `cara_sop` dibaca `luar` 13, `data_perkiraan` dibaca `data_bisnis` 10, `data_bisnis` dibaca `data_perkiraan` 9. Pertukaran `luar`/`cara_sop` ini wajar: pertanyaan umum berbentuk "bagaimana cara ..." mirip pertanyaan SOP.

**Ambang** (skor terkalibrasi out-of-fold, 2.400 kalimat, akurasi semua kalimat 0,938):

| Ambang `model_llm` | Dijawab model | Akurasi yang dijawab | Ke LLM |
|---|---|---|---|
| 0,50 | 96,0% | 94,9% | 4,0% |
| 0,60 | 90,8% | 96,8% | 9,2% |
| 0,65 | 88,6% | 97,2% | 11,4% |
| **0,70 (dipakai)** | 86,5% | 97,8% | 13,5% |
| 0,80 | 80,5% | 98,4% | 19,5% |
| 0,90 | 67,5% | 99,5% | 32,5% |

Ambang 0,70 tetap: menaikkannya menukar sedikit akurasi dengan jauh lebih banyak panggilan LLM, dan LLM punya kuota serta batas waktu. Untuk `document`, batas 0,60 / selisih 0,15 sekarang menanyakan balik 6,5% dengan akurasi 96,5%. Pada skor 0,60 selisih 0,05 sampai 0,20 hasilnya sama, jadi selisih bukan penentu di data ini; skor 0,70 menanyakan balik 11,1%. Tidak diubah.

**Diterapkan setelah tuning: jalur `document` ikut memeriksa kata asing.** Sebelumnya `document` mengabaikan rasio kata asing. Dengan aturan "kata asing < 40%", tanya balik naik dari 6,5% ke 9,2% pada data latih dan dari 5,0% ke 8,1% pada data uji, dengan akurasi yang dijawab 96,5% ke 96,8% (latih) dan 96,3% ke 96,6% (uji). Untungnya kecil, tetapi arahnya konsisten, dan kalimat dengan kata asing ≥ 40% (3,0% dari data latih) hanya benar 80,6%. Jawaban salah lebih mahal daripada pertanyaan balik, jadi saya condong menerapkannya. Karena ini mengubah perilaku `document`, FS perlu diberi tahu (tidak ada perubahan bentuk respons). Tabel bahasa Jawa di bawah dan angka `document` 6,5% di atas adalah ukuran sebelum aturan ini.

**Uji awal bahasa Jawa** (12 kalimat buatan asisten, belum diperiksa penutur asli, bukan data latih; hanya petunjuk): `model_llm` tanpa LLM menjawab sendiri 4 dari 12 (4 benar), sisanya diteruskan ke LLM. Sebelum aturan baru, `document` menjawab 10 dari 12, benar 8, salah pada "kepriye carane nambah stok awal" (dibaca `data_produksi`, 60% kata asing) dan "kapan kafe rimba pesen maneh" (dibaca `data_bisnis`). Jadi `document` bisa menjawab salah pada bahasa daerah; ini alasan tambahan untuk aturan baru. Sampel 12 terlalu kecil untuk angka akurasi.

## Uji pertanyaan di luar konteks

`test_luar.py` menguji 26 pertanyaan yang tidak ada di dataset (umum seperti cuaca dan harga bitcoin, serta pertanyaan yang menyebut jahe, kunyit, atau temulawak tetapi bukan soal aplikasi), dengan LLM dimatikan, jadi yang diukur hanya model terlatih. Syaratnya: pertanyaan tidak boleh masuk ke intent data. Hasilnya:

| Kebijakan | `luar` (ditolak) | Tanya balik | Masuk intent data |
|---|---|---|---|
| `model_llm` (bawaan) | 22 | 4 | 0 |
| `document` | 23 | 3 | 0 |

Pertanyaan umum yang menyebut bahan jamu ("cara menanam jahe di pot", "manfaat temulawak") juga ditolak dengan benar. Tetapi jumlahnya baru 26, jadi hasil ini belum cukup untuk menyimpulkan banyak (lihat keterbatasan).

## Akurasi `/extract` dan pertanyaan dalam konteks

`evaluasi_extract.py` menguji 25 chat buatan (bergaya pesan WhatsApp, semuanya DUMMY, bukan data klien) yang kolomnya sudah dilabeli tangan: produk, pemesan (cabang/mitra), periode (tanggal), dan jumlah. Lima chat sengaja ambigu dan harus masuk `ambigu[]`, bukan ditebak. Tanpa LLM dan tanpa jaringan. Jalankan `python evaluasi_extract.py`.

| Kolom | Benar | Akurasi |
|---|---|---|
| produk | 25/25 | 100% |
| pemesan | 25/25 | 100% |
| periode | 25/25 | 100% |
| jumlah | 23/25 | 92% |
| ambigu ditandai, tidak ditebak | 25/25 | 100% |

Dua salah, keduanya sama: angka tanpa satuan ("jahe 300", "jahe 200 kafe rimba") tidak dibaca sebagai jumlah. Itu disengaja agar tidak menebak, tetapi tetap dihitung salah di sini. "jahe 300" juga ditandai ambigu pada produknya (Jahe Merah atau Jahe Hangat). Set ini kecil, dan labelnya ditulis oleh orang yang sama dengan penulis kodenya, jadi 100% di sini belum menjamin chat asli.

`test_extract_eval.py` menjaga angka ini tidak turun, dan memeriksa 12 pertanyaan yang sesuai konteks (omzet, stok, perkiraan, resep, cara memakai aplikasi) tidak ditolak sebagai `luar`. Bersama 26 pertanyaan di luar konteks di atas, ini memenuhi syarat minimal 10 + 10.

## Uji `data_bisnis` dan `data_perkiraan` dengan nama baru

`test_bisnis_perkiraan.py`: 20 pertanyaan (10 per intent) dengan nama pemesan dan kata waktu yang tidak ada di dataset, tanpa LLM, hanya model terlatih. Hasil: 19 dijawab benar, 0 ditanyakan balik, 1 salah yakin: "toko melati biasanya pesan tiap berapa hari" dibaca `data_bisnis`, padahal pertanyaan kebiasaan seperti ini seharusnya `data_perkiraan`. Dicatat sebagai `xfail`. Sampel kecil dan ditulis penulis kode, jadi 95% bukan angka akurasi sebenarnya.

## Perkiraan bulanan: pembanding dua model (pengganti sementara bagian DS)

Project Plan meminta perkiraan **bulanan** per jamu, minimal dua model, rolling origin, MAE, WAPE, dan MASE, serta status "Belum bisa diperkirakan" bila riwayat kurang dari 12 bulan. Model DS yang asli belum ada di repo ini, jadi AE menyiapkan `forecast_bulanan.py` agar tabelnya ada dan bisa diganti DS. Ini **tidak** dipasang di `/forecast` (endpoint itu mingguan, `forecast_baseline.py`).

- **Data:** `data/dummy_bulanan.csv`, buatan generator (`python forecast_bulanan.py`), semua baris berlabel `DUMMY`. 10 produk: 8 punya 24 bulan, 2 hanya 6 bulan. Tidak ada data klien.
- **Model:** (1) *seasonal naive*, bulan yang sama tahun lalu; (2) *Holt teredam* (α 0,4, β 0,1, φ 0,9, tetap, tidak disetel pada bulan yang dinilai).
- **Evaluasi:** rolling origin pada 3 bulan terakhir, tiap bulan diprediksi hanya dari bulan sebelumnya (satu langkah). Dinilai 8 produk (24 bulan); 2 produk 6 bulan tampil "belum_bisa_diperkirakan" tanpa angka.

| Model | MAE (sachet) | WAPE | MASE |
|---|---|---|---|
| Seasonal naive | 212,4 | 0,086 | 0,824 |
| Holt teredam | 340,3 | 0,138 | 1,169 |

MASE di bawah 1 berarti lebih baik daripada "sama seperti bulan lalu". **Jangan baca tabel ini sebagai bukti untuk data Boja asli.** Generator menanam pola musiman yang rapi (gelombang tahunan + derau 7%), jadi seasonal naive hampir pasti menang di sini. Pada data nyata yang pendek, hasilnya bisa terbalik: notebook DS pada 318 baris asli justru menunjukkan patokan sederhana sulit dikalahkan. Alasan pemilihan model yang sah baru bisa ditulis setelah DS menjalankan hal yang sama pada data mereka.

## Panduan (RAG) dan bukti resep tidak bocor

Intent `cara_sop` dijawab dari dokumen di `panduan/`, bukan dari ingatan LLM. Tiap file `.md` wajib punya `judul` dan `jenis` di bagian atas, dan jenisnya harus salah satu dari `cara_mencoba`, `sop`, `rumus`. Saat ini isinya dua dokumen rumus (saran produksi, kebutuhan bahan) yang disalin dari rencana teknis, dan dua **draf AE** ditulis dari Project Plan (cara mencoba, SOP pencatatan harian). SOP dari notula kunjungan dan halaman "Cara mencoba" resmi **belum ada**; tim boleh menggantinya.

- **Pencarian:** dokumen dipotong ±300 kata dengan tumpang tindih 40 kata, lalu dicari dengan TF-IDF (kata tunggal dan berpasangan). Indeks dibangun ulang tiap server start (disk Render gratis dihapus saat restart). Ini bukan embedding dan bukan ChromaDB: dokumennya kecil, TF-IDF tidak menambah dependensi dan tidak butuh jaringan. Bila dokumen asli tim membuat hasilnya buruk, ganti `build_index` di `rag.py`; `search` tetap sama.
- **Relevan atau tidak:** skor TF-IDF saja tidak cukup membedakan (pada 20 pertanyaan uji, skor pertanyaan yang relevan dan yang tidak relevan saling tumpang tindih). Potongan hanya dipakai bila sebagian besar kata isi pertanyaan (≥ 60%, dicocokkan lewat 4 huruf awal) ada di potongan itu. Tidak ada potongan yang lolos → jawaban tetap "saya belum menemukan panduan yang menjawab", **tanpa memanggil LLM**.
- **Hasil evaluasi** (`test_rag.py`, empat dokumen): 12 pertanyaan yang relevan semuanya menempatkan dokumen yang benar di peringkat 1, dan 8 pertanyaan di luar panduan semuanya tidak mengembalikan apa-apa. Aturan di atas ditentukan sambil melihat 20 pertanyaan itu, jadi angka ini bukan bukti. Karena itu ditambah 10 pertanyaan yang ditulis sesudahnya: 3 dari 4 yang relevan benar, dan 5 dari 6 di luar panduan benar. Dua yang salah ("cadangan persen dipakai untuk apa" menemukan dokumen yang keliru, "apa itu hari libur nasional" menemukan potongan karena kata "hari" dan "libur" ada di panduan) dicatat sebagai `xfail` agar kelemahannya tidak tersembunyi.
- **Evaluasi ini masih lemah**: empat dokumen, dan dua di antaranya (`cara-mencoba-aplikasi.md`, `sop-pencatatan-harian.md`) adalah **draf AE** yang ditulis dari Project Plan, bukan dokumen resmi Boja. Peringkat 1 benar bisa kebetulan, dan menambah dokumen mengubah bobot kata (satu kasus `xfail` lama jadi lulus karena itu). Evaluasi perlu diulang setelah dokumen asli menggantikan draf.
- **Resep tidak bisa masuk indeks.** Pemuat dokumen menolak jenis selain tiga di atas dan menolak dokumen yang memuat kata "resep", "takaran", atau "komposisi" (judul maupun isi); server gagal start bila ada yang melanggar (`test_rag.py`, `test_config.py`). Tes juga memeriksa bahwa isi `panduan/` yang sebenarnya bersih, bahwa prompt ke LLM (di luar system prompt yang justru melarang kata-kata itu) tidak memuat kata resep, dan bahwa pertanyaan tidak muncul di log (`test_ask_api.py`).
- **Batas pemeriksaan resep:** penjagaan ini berbasis kata. Dokumen yang membahas resep dengan kata lain ("campuran bahan", daftar angka gram) lolos. Penjagaan sebenarnya adalah orang yang menaruh file di `panduan/`: jangan memasukkan resep.

## Bot Telegram

Opsional (MS3). Bot hanya meneruskan: pertanyaan dikirim ke **Express** (yang memegang data, panggilan AI, dan `ai_riwayat`), jawabannya dikirim balik ke Telegram.

- Webhook dicek lewat header `X-Telegram-Bot-Api-Secret-Token` (bukan `X-Internal-Key`); yang salah ditolak `401`.
- Hanya `chat_id` di `TELEGRAM_ALLOWED_CHAT_IDS` yang dibalas. Chat lain diabaikan tanpa balasan dan hanya `chat_id`-nya yang dicatat di log (bukan teksnya).
- Bot memanggil Express dengan kunci sendiri: `X-Bot-Key` dan `X-Telegram-Chat-Id`, tanpa cookie admin. Jalur yang dipakai (**usul, belum ada di Express**): `GET /bot/ringkas` → `{ ringkasan }` dan `POST /bot/tanya { pertanyaan }` → `{ jawaban }`. Express yang mencatat ke `ai_riwayat` dengan pelaku `telegram:<chat_id>`.
- Express gagal, lambat, atau menjawab kosong → balasan tetap dan sopan ("layanan sedang bermasalah"), tanpa rincian error. Pertanyaan lebih dari 500 huruf ditolak sebelum ke Express.
- Tidak ada pesan terjadwal. Ringkasan pagi otomatis butuh kesepakatan tim dan belum dibuat.
- Token bot ada di URL API Telegram, jadi log httpx diturunkan ke WARNING; tes memastikan token dan teks pertanyaan tidak muncul di log.
- **Belum pernah dicoba dengan Telegram atau Express sungguhan**: semua tes memakai transport palsu. Cara mendaftarkan webhook ada di bagian Deploy.

## Keterbatasan

1. **Data buatan, bukan chat asli.** Dataset intent kami (3.015 kalimat) dibuat dari GPT (1.630), tulisan tim (1.055), dan augmentasi (330), karena data chat asli Boja belum kami terima. Jadi F1 0,94 hanya membuktikan model bisa membedakan kalimat bergaya data ini, bukan chat admin sungguhan. Untuk mengurangi risikonya, kalimat yang tidak dikenali model diteruskan ke LLM atau ditanyakan balik.
2. **Data uji berasal dari sumber yang sama dengan data latih.** Parafrase dari satu induk tidak pernah terpisah antara data latih dan uji, tetapi keduanya tetap dibuat oleh generator dan penulis yang sama. Data uji juga sudah beberapa kali kami lihat (sebelum dan sesudah memperbaiki label), jadi angkanya kemungkinan sedikit lebih optimis dari kenyataan.
3. **Pertanyaan pendek dan ambigu bisa dijawab terlalu yakin.** "gimana stok?" dibaca `cara_sop` dengan skor 0,997, padahal bisa berarti jumlah stok (`data_produksi`). Ambang skor tidak menangkap kasus ini karena modelnya merasa yakin.
4. **Bahasa daerah belum cukup terwakili.** Dataset tidak memuat bahasa Jawa, dan sebagian kata daerah lain (misalnya "caro", "dak tau nian") belum dikenali. Kalimat dengan 40% kata asing atau lebih diteruskan ke LLM walau model yakin, tetapi itu hanya pengaman, bukan pengganti data.
5. **Batas antar intent memang kabur**, terutama `data_bisnis` dengan `data_perkiraan` dan `cara_sop` dengan `data_produksi`. `data_resep` punya data paling sedikit (209 kalimat) dan recall terendah (0,886), jadi sebagian permintaan resep terbaca `luar`. Dampaknya menolak, bukan membocorkan, tetapi pengguna sah bisa ikut ditolak.
6. **Semua uji tambahan kami tulis sendiri dan jumlahnya kecil.** 26 pertanyaan di luar konteks (semuanya aman), 25 chat untuk `/extract`, dan 20 pertanyaan `data_bisnis`/`data_perkiraan` (satu salah yakin) ditulis oleh pembuat sistem. Lolos semua belum berarti tidak ada yang lolos di pemakaian nyata, dan akurasi `/extract` 100% pada produk, pemesan, dan periode cenderung optimis.
7. **LLM belum diuji sungguhan.** Hanya 65 kalimat yang diteruskan ke LLM pada data uji, jadi ketidakpastiannya sekitar 10 poin persentase. `/ask`, `/explain`, dan `/insight` diuji dengan LLM palsu, dan Gemini (penyedia kedua, bisa dijadikan pertama lewat `LLM_PROVIDER_ORDER`) belum pernah dipanggil dengan key asli (skripnya `cek_llm_asli.py`). Penjaga angka kami ketat: pembulatan atau penjumlahan oleh LLM dianggap angka asing dan jawabannya jatuh ke template.
8. **`/forecast` hanya model sementara.** Isinya rata-rata bergerak dan Holt teredam atas total mingguan, sebagai pembanding dari AE, bukan model DS. Kisarannya perkiraan ± 1,5 × MAE, bukan interval statistik, dan belum diuji pada data bulanan 24 bulan seperti yang diminta Project Plan.
9. **Latensi diukur di satu mesin**, satu permintaan sekali jalan. Belum ada uji beban, dan angkanya tidak mencakup panggilan LLM.
10. **Kontrak API masih usulan** sampai FS dan DS menyetujuinya (`docs/rencana-teknis.md` A.14, daftar pertanyaan di `docs/pertanyaan-untuk-tim.md`).

## Uji dengan LLM sungguhan

Semua tes otomatis memakai LLM palsu. Untuk mencoba penyedia asli, isi key di `.env` lalu jalankan `python cek_llm_asli.py`. Skrip memanggil tiap penyedia yang punya key (5 klasifikasi intent dan 1 jawaban `/ask` dengan pemeriksaan angka) dan mencetak PASS/FAIL tanpa menampilkan key. Hasil terakhir yang dijalankan manusia: belum ada.

## Menjalankan di lokal

```bash
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # isi INTERNAL_API_KEY
uvicorn main:app --reload --port 8000
```

Swagger ada di <http://127.0.0.1:8000/docs> (hanya saat `APP_ENV=development`).

## Env

| Nama | Wajib | Isi |
|---|---|---|
| `INTERNAL_API_KEY` | ya | Dicocokkan dengan header `X-Internal-Key`. **Nilainya harus sama** dengan `ML_INTERNAL_KEY` di repo FS |
| `APP_ENV` | tidak | `development` (bawaan) atau `production`. Production menutup `/docs`, `/redoc`, `/openapi.json` |
| `CLASSIFY_POLICY` | tidak | `model_llm` (bawaan) atau `document` |
| `LLM_FALLBACK_ENABLED` | tidak | `false` mematikan semua panggilan LLM. `/classify` jalan tanpa cadangan, `/ask` selalu menjawab dari template |
| `AI_API_KEY` | tidak | Kunci GLM (lewat router), penyedia pertama |
| `GEMINI_API_KEY` | tidak | Kunci Gemini, penyedia kedua (model bisa diganti lewat `GEMINI_MODEL`) |
| `LLM_PROVIDER_ORDER` | tidak | Urutan penyedia, bawaan `router-glm,gemini,groq`. Yang tidak ditulis dimatikan, nama salah membuat server gagal start. Project Plan Asah menyebut Gemini: pakai `gemini,router-glm,groq` |
| `GROQ_API_KEY` | tidak | Kunci Groq, cadangan terakhir |
| `GUIDE_DIR` | tidak | Folder dokumen panduan untuk `cara_sop` (bawaan: `panduan/` di samping `main.py`). Dokumen yang tidak boleh masuk (resep, jenis tidak dikenal) menghentikan server saat start |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_ALLOWED_CHAT_IDS`, `EXPRESS_BASE_URL`, `EXPRESS_BOT_KEY` | tidak | Bot Telegram. **Kelima-limanya diisi atau tidak sama sekali**; terisi sebagian membuat server gagal start. `TELEGRAM_ALLOWED_CHAT_IDS` berisi angka dipisah koma. `EXPRESS_BASE_URL` sampai `/api/v1` (bot memanggil `/bot/ringkas` dan `/bot/tanya`). Token bot hanya di env server |
| `PORT` | hosting | Diisi hosting (Render) |

Nilai env salah membuat server **gagal start** dengan pesan jelas. Kunci hanya di `.env` (sudah di `.gitignore`) dan di secrets hosting, tidak pernah di kode atau chat.

## Bentuk request dari Express

Express (FS) memakai nama field yang sedikit berbeda dari usul awal AE. AE menerima **keduanya** (`test_fs_contract.py`), dan respons memuat kedua nama:

| Endpoint | Yang diterima tambahan dari Express | Yang ditambahkan di respons |
|---|---|---|
| `/extract` | `hari_ini` (= `today`), `produk` dan `pemesan` di tingkat atas (= `master.*`) | `produk_id`, `pemesan_id`, `area` (null bila tidak ada atau ambigu); `periode[]` memuat `dari`/`sampai` di samping `mulai`/`selesai` |
| `/explain` | `nama` (= `produk`); `produk_id` dan `riwayat` diabaikan | `faktor` (dari request, apa adanya) |
| `/insight` | `mingguan` dengan `produk_id` (= `agregat` dengan `produkId`); tanpa `today` dipakai tanggal Jakarta hari ini | `ringkasan` dan `temuan[]` (`produk_id`, `jenis`, `pesan`) yang disusun dari kalimat yang sudah lolos cek angka |

## Contoh pemanggilan

Ganti `GANTI_DENGAN_KUNCI` dengan nilai `INTERNAL_API_KEY`. Teks chat selalu di body JSON, tidak pernah di URL.

```bash
curl http://127.0.0.1:8000/health
# {"ok":true,"modelIntent":"svm-calibrated-v1","modelForecast":null}
```

```bash
curl -X POST http://127.0.0.1:8000/classify \
  -H "X-Internal-Key: GANTI_DENGAN_KUNCI" -H "Content-Type: application/json" \
  -d '{"text":"omzet bulan ini berapa"}'
# {"intent":"data_bisnis","skor":0.995,"model":"model","aksi":"jawab","pilihan":[]}
```

```bash
curl -X POST http://127.0.0.1:8000/extract \
  -H "X-Internal-Key: GANTI_DENGAN_KUNCI" -H "Content-Type: application/json" \
  -d '{"text":"pesanan pak joko kunyit asam 40 bks bulan lalu","today":"2026-12-20",
       "master":{"produk":[{"id":"KA","nama":"Kunyit Asam","alias":["ka"]}],
                 "pemesan":[{"id":"P3","nama":"Pak Joko","area":"Solo"}]}}'
# {"produk":[{"id":"KA","nama":"Kunyit Asam"}],"pemesan":[{"id":"P3","nama":"Pak Joko"}],
#  "periode":[{"mulai":"2026-11-01","selesai":"2026-11-30","label":"bulan lalu"}],
#  "jumlah":[{"nilai":40,"satuan":"bungkus"}],"ambigu":[]}
```

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "X-Internal-Key: GANTI_DENGAN_KUNCI" -H "Content-Type: application/json" \
  -d '{"pertanyaan":"Kenapa Rempah Pagi harus dibuat 2.500?","halaman":"beranda",
       "intent":"data_produksi","skor":0.93,
       "konteks":{"saran":[{"produk":"Rempah Pagi","buat":2500,"satuan":"sachet","stok":800}]}}'
# 200 {"intent","skor","jawaban","sumber","status":"ok"|"template"|"ditolak","model","template_guard"}
```

Kode error: `401` kunci salah atau tidak ada · `413` body lebih dari 2 MB (`PAYLOAD_TOO_LARGE`) · `422` input tidak sah (teks kosong atau lebih dari 500 huruf, `data_resep` atau konteks berisi resep di `/ask`) · `429 AI_QUOTA` · `504 AI_TIMEOUT` · `502 AI_ERROR` (tiga terakhir hanya `/ask`).

## Tes

```bash
pytest -q                    # semua tes
python evaluasi_model.py     # mengulang tabel perbandingan model (sekitar satu menit)
```

Tidak ada tes yang memanggil LLM atau API luar sungguhan. Tes `/ask` memakai LLM palsu (`app.dependency_overrides[get_llm]`).

## Deploy

Start command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Isi env di secrets hosting, bukan di repo: minimal `INTERNAL_API_KEY` dan `APP_ENV=production`, lalu `AI_API_KEY` (dan `GROQ_API_KEY` bila dipakai). Express memanggil `/health` saat start dan tiap 10 menit, sekalian membangunkan service di paket gratis.

Deploy dan pengisian secret produksi dikerjakan manusia.

### Deploy ke Hugging Face Spaces (Docker, tanpa kartu)

Repo punya `Dockerfile` (port 7860, pengguna non-root). Langkah singkatnya:

1. Buat akun di huggingface.co, lalu **New Space**: SDK **Docker**, template **Blank**, hardware **CPU basic (gratis)**.
2. Di Space itu, **Settings → Variables and secrets**, isi sebagai **Secret**: `INTERNAL_API_KEY`, `AI_API_KEY`, dan `GEMINI_API_KEY` (bila ada); sebagai **Variable**: `APP_ENV` (`development` untuk demo Swagger, `production` setelahnya).
3. Space membaca metadata dari awal `README.md`, jadi pakai branch `hf-space` (README yang sama dengan tambahan metadata) dan kirim ke Space:
   ```bash
   git remote add space https://huggingface.co/spaces/<akun>/<nama-space>
   git push space hf-space:main
   ```
   Saat diminta kata sandi, tempel **Access Token** HF (Settings → Access Tokens, izin *Write*), bukan kata sandi akun.
4. Tunggu build selesai (beberapa menit). Alamatnya `https://<akun>-<nama-space>.hf.space`; cek `/health`.

Space gratis tertidur bila lama tidak dipakai dan bangun lagi saat ada permintaan (Express memanggil `/health` tiap 10 menit, jadi biasanya tetap hangat).

### Alamat layanan online

Alamat belum ada karena layanan belum dideploy, dan alamatnya baru diketahui setelah hosting (mis. Hugging Face Spaces atau Render) membuatkannya. Urutannya:

1. Deploy repo ini dengan start command di atas dan isi secrets di hosting.
2. Hosting memberi alamat, misalnya `https://<nama-layanan>.hf.space`.
3. Isi alamat itu di tabel di bawah, ganti `<alamat>`, lalu commit.
4. Beri alamat yang sama ke FS untuk dipakai Express memanggil layanan ini (bersama `ML_INTERNAL_KEY`).

| Layanan | Alamat | Status |
|---|---|---|
| ml-service (FastAPI, repo ini) | `<alamat>` | belum dideploy |
| `GET /health` | `<alamat>/health` | sama |
| Swagger | `<alamat>/docs` | lihat bagian di bawah |

### Swagger (`/docs`) online atau tertutup

Project Plan Asah menyebut `/health` dan `/docs` harus bisa diakses online. Di sisi lain checklist keamanan kami (`docs/checklist-pengembangan.md`) meminta `/docs` tidak terbuka bebas di produksi. Dua hal ini bertentangan, jadi kami jadikan pilihan lewat `APP_ENV`:

| Mode | `/health` | `/docs`, `/redoc`, `/openapi.json` | Dipakai untuk |
|---|---|---|---|
| `APP_ENV=production` (bawaan deploy) | terbuka | **404** | Layanan sehari-hari. Express adalah satu-satunya pemanggil |
| `APP_ENV=development` | terbuka | terbuka | Demo dan penilaian Swagger |

Untuk menunjukkan Swagger ke juri, ubah `APP_ENV` menjadi `development` di secrets hosting, lalu deploy ulang (atau restart), dan kembalikan ke `production` setelah demo. Membuka `/docs` tidak membuka data: semua endpoint selain `/health` tetap menolak permintaan tanpa header `X-Internal-Key` yang benar (401). Yang terlihat hanya nama endpoint, bentuk request/response, dan contoh berlabel dummy.

### Mendaftarkan webhook Telegram

Setelah server tampil di internet dengan HTTPS dan env bot terisi, daftarkan sekali (ganti nilai di dalam kurung; jangan menaruh token di chat atau commit):

```bash
curl -s "https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook" \
  --data-urlencode "url=https://<alamat-layanan-ai>/telegram/webhook" \
  --data-urlencode "secret_token=<TELEGRAM_WEBHOOK_SECRET>"
```

## Aturan yang dijaga kode

1. Angka di jawaban LLM harus ada di `konteks`, baik ditulis dengan digit maupun dengan kata ("dua ribu lima ratus"). Kalau tidak, jawaban diganti template.
2. Resep tidak pernah dikirim ke LLM.
3. Teks chat tidak masuk log dan tidak ada di URL.
4. FastAPI tidak menyentuh database dan LLM tidak menulis SQL. Data datang dari Express lewat `konteks` dan `master`.
