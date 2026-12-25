import math

import pytest

from answer_templates import build_template_answer
from grounding import find_foreign_numbers
from test_saran_template import PENGATURAN, row

# The template answers the question first, like a person would, instead of listing the data.

RP = row(produkId="AL", nama="Jamu Rempah Pagi", isi=900, cukupHari=5.6004978220286254, perlu=2000,
         mulaiDalamHari=1, status="segera")
JJ = row(produkId="BE", nama="Jamu Jahe Hangat", isi=0, cukupHari=0, perlu=500, mulaiDalamHari=-4, status="segera")
KA = row(produkId="CI", nama="Jamu Kunyit Asam", isi=4500, perlu=0, status="lebih")
TL = row(produkId="DU", nama="Jamu Temulawak", isi=1000, cukupHari=7.77, perlu=2000, mulaiDalamHari="[dirahasiakan]", status="perlu")
BH = row(produkId="EF", nama="Jamu Beras Kencur", isi=None, cukupHari=None, perlu=None, status="belum-hitung")


def ask(pertanyaan, rows):
  return build_template_answer("data_produksi", {"saran": rows, "pengaturan": PENGATURAN}, pertanyaan)[0]


def first_line(text):
  return text.strip().splitlines()[0]


@pytest.mark.parametrize("pertanyaan, rows, starts", [
  ("kenapa jamu rempah pagi perlu dibuat?", [RP], "Jamu Rempah Pagi perlu dibuat 2.000 sachet"),
  ("berapa jamu rempah pagi yang perlu dibuat?", [RP], "Jamu Rempah Pagi perlu dibuat 2.000 sachet"),
  ("kapan jamu rempah pagi harus mulai diproduksi?", [RP], "Jamu Rempah Pagi sebaiknya mulai diproduksi paling lambat 1 hari lagi"),
  ("kapan jamu jahe hangat harus mulai diproduksi?", [JJ], "Jamu Jahe Hangat sebaiknya mulai diproduksi sekarang"),
  ("kenapa jamu kunyit asam perlu dibuat?", [KA], "Jamu Kunyit Asam belum perlu dibuat sekarang"),
  ("kenapa jamu beras kencur perlu dibuat?", [BH], "Isi gudang Jamu Beras Kencur belum dihitung"),
])
def test_one_product_answer_starts_with_the_answer(pertanyaan, rows, starts):
  assert first_line(ask(pertanyaan, rows)).startswith(starts)


def test_why_gives_the_reason_in_plain_words():
  text = ask("kenapa jamu rempah pagi perlu dibuat?", [RP])
  assert "isi gudang tinggal 900 sachet, cukup ±5 hari" in text
  assert "Segera" in text


def test_a_hidden_start_day_is_simply_not_mentioned():
  text = ask("kapan jamu temulawak harus mulai diproduksi?", [TL])
  assert "dirahasiakan" not in text
  assert first_line(text).startswith("Jamu Temulawak perlu dibuat 2.000 sachet")


def test_list_question_names_only_what_must_be_made_urgent_first():
  text = ask("racikan apa yang perlu dibuat minggu ini?", [KA, TL, RP, JJ, BH])
  assert first_line(text) == "Yang perlu dibuat sekarang:"
  bullets = [line for line in text.splitlines() if line.startswith("•")]
  # same order as the Beranda: the one that had to start earliest first
  assert bullets[0].startswith("• Jamu Jahe Hangat: 500 sachet, Segera")
  assert bullets[1].startswith("• Jamu Rempah Pagi: 2.000 sachet, Segera")
  assert bullets[2].startswith("• Jamu Temulawak: 2.000 sachet, Perlu")
  assert "Kunyit Asam" not in "\n".join(bullets)
  assert "Isi gudang Jamu Beras Kencur belum dihitung" in text


def test_list_question_with_nothing_to_make():
  assert first_line(ask("racikan apa yang perlu dibuat?", [KA])) == "Tidak ada racikan yang perlu dibuat sekarang."


def test_redacted_single_name_becomes_this_product():
  text = ask("kenapa jamu kunyit asam perlu dibuat?", [row(nama="Jamu [bahan] Asam", status="lebih")])
  assert "[bahan]" not in text
  assert first_line(text).startswith("Racikan ini belum perlu dibuat sekarang")


def test_answers_are_short_and_end_with_one_short_note():
  for pertanyaan, rows in [("kenapa jamu rempah pagi perlu dibuat?", [RP]), ("racikan apa yang perlu dibuat?", [RP, JJ, KA])]:
    text = ask(pertanyaan, rows)
    assert text.endswith("(Rangkuman otomatis dari data aplikasi.)")
    assert len(text) < 400


@pytest.mark.parametrize("pertanyaan, rows", [
  ("kenapa jamu rempah pagi perlu dibuat?", [RP]),
  ("kapan jamu jahe hangat harus mulai diproduksi?", [JJ]),
  ("racikan apa yang perlu dibuat minggu ini?", [KA, TL, RP, JJ, BH]),
])
def test_no_number_outside_the_konteks_except_whole_days(pertanyaan, rows):
  konteks = {"saran": rows, "pengaturan": PENGATURAN}
  text = build_template_answer("data_produksi", konteks, pertanyaan)[0]
  allowed = {**konteks, "_floors": [math.floor(r["cukupHari"]) for r in rows if isinstance(r.get("cukupHari"), (int, float))]}
  assert find_foreign_numbers(text, allowed) == []


# data_bisnis: Express sends ringkasan {nota, omzet, piutang} and the pesanan rows of the period.
BISNIS = {
  "ringkasan": {"nota": 4, "omzet": 9500000.0, "piutang": 1500000.0},
  "pesanan": [
    {"id": "1", "no": "DEMO-01", "tanggal": "2026-12-20", "pemesan": "Kedai Purnama", "statusBayar": "lunas", "total": 4000000.0, "pembayaran": 4000000.0},
    {"id": "2", "no": "DEMO-02", "tanggal": "2026-12-18", "pemesan": "Warung Lentera", "statusBayar": "belum", "total": 1500000.0, "pembayaran": 0.0},
    {"id": "3", "no": "DEMO-03", "tanggal": "2026-12-10", "pemesan": "Kedai Purnama", "statusBayar": "lunas", "total": 2500000.0, "pembayaran": 2500000.0},
    {"id": "4", "no": "DEMO-04", "tanggal": "2026-12-05", "pemesan": "Kafe Sumber", "statusBayar": "lunas", "total": 1500000.0, "pembayaran": 1500000.0},
  ],
}


def bisnis(pertanyaan, konteks=BISNIS):
  return build_template_answer("data_bisnis", konteks, pertanyaan)[0]


@pytest.mark.parametrize("pertanyaan", ["siapa pemesan paling banyak bulan ini?", "pemesan terbanyak bulan ini siapa?",
                                        "siapa pelanggan terbesar?"])
def test_top_customer_question_names_the_customer(pertanyaan):
  assert first_line(bisnis(pertanyaan)) == "Pemesan dengan nilai pesanan terbesar: Kedai Purnama, 2 nota senilai Rp6.500.000."


def test_other_business_questions_get_the_summary_first():
  assert first_line(bisnis("berapa omzet bulan ini?")) == "Ada 4 nota senilai Rp9.500.000, dan Rp1.500.000 belum dibayar."


def test_business_answer_without_orders():
  text = bisnis("siapa pemesan paling banyak?", {"ringkasan": {"nota": 0, "omzet": 0, "piutang": 0}, "pesanan": []})
  assert first_line(text) == "Belum ada pesanan pada periode ini."


def test_business_answer_has_no_raw_rows():
  text = bisnis("siapa pemesan paling banyak bulan ini?")
  for raw in ["statusBayar", "status bayar", "DEMO-01", "pembayaran"]:
    assert raw not in text
