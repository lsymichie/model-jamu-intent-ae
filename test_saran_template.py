import math

import pytest

from answer_templates import build_template_answer
from grounding import find_foreign_numbers

# The saran rows exactly as Express builds them (ai.repo.js buildKonteksProduksi + calculateSaran).
def row(**changes):
  data = {"produkId": "CI", "nama": "Jamu Kunyit Asam", "isi": 4500, "perkiraan30": 1768, "dalamProses": 0,
          "perHari": 58.93333333333333, "cukupHari": 76.35746606334843, "target": 1231.7066666666667,
          "batasSimpan": 1768, "perlu": 0, "mulaiDalamHari": 72, "status": "lebih"}
  data.update(changes)
  return data


PENGATURAN = {"gramPerSachet": 5, "kemasPerHari": 2500, "hariKerja": ["[dirahasiakan]", 4, 5], "masaSimpan": 30}


def answer(rows, **extra):
  return build_template_answer("data_produksi", {"saran": rows, "pengaturan": PENGATURAN, **extra})[0]


def floors(konteks):
  """Whole days ("cukup ±76 hari") are the only numbers the saran template derives."""
  return {**konteks, "_floors": [math.floor(r["cukupHari"]) for r in konteks["saran"] if r.get("cukupHari") is not None]}


@pytest.mark.parametrize("status, must, must_not", [
  ("segera", ["Segera dibuat", "Perlu dibuat 1.500 sachet", "mulai paling lambat 3 hari lagi"], ["Belum perlu"]),
  ("perlu", ["Perlu dibuat", "Perlu dibuat 1.500 sachet"], ["Belum perlu"]),
  ("aman", ["Aman", "Belum perlu dibuat"], ["Perlu dibuat 1.500"]),
  ("rencana", ["Sudah direncanakan"], ["Perlu dibuat 1.500"]),
  ("lebih", ["Kebanyakan", "Belum perlu dibuat"], ["Perlu dibuat 0"]),
  ("belum", ["Belum bisa diperkirakan"], ["Perlu dibuat"]),
  ("belum-hitung", ["Isi gudang belum dihitung"], ["Perlu dibuat"]),
])
def test_each_status_reads_as_a_sentence(status, must, must_not):
  text = answer([row(status=status, perlu=1500 if status in ("segera", "perlu") else 0, mulaiDalamHari=3)])
  for phrase in must:
    assert phrase in text
  for phrase in must_not:
    assert phrase not in text


def test_no_raw_fields_long_decimals_or_settings():
  text = answer([row()])
  for raw in ["58,93", "76,35", "1.231,7", "produk id", "per hari", "dirahasiakan", "Pengaturan", "batas simpan", "CI"]:
    assert raw not in text
  assert "Isi gudang 4.500 sachet, cukup ±76 hari" in text


def test_start_today_and_overdue():
  assert "mulai hari ini" in answer([row(status="segera", perlu=500, mulaiDalamHari=0)])
  assert "sebaiknya mulai sekarang" in answer([row(status="segera", perlu=500, mulaiDalamHari=-2)])


def test_redacted_name_is_left_out_for_one_product_because_express_names_it():
  text = answer([row(nama="Jamu [bahan] Asam")])
  assert "[bahan]" not in text


def test_many_products_put_the_urgent_ones_first_and_cut_the_list():
  rows = [row(produkId=str(i), nama=f"Racikan {chr(65 + i)}", status="aman") for i in range(6)]
  rows.append(row(produkId="Z", nama="Racikan Penting", status="segera", perlu=2000, mulaiDalamHari=1))
  text = answer(rows)
  lines = [line for line in text.splitlines() if line.startswith("•")]
  assert lines[0].startswith("• Racikan Penting")
  assert len(lines) == 6  # five products and the "more" line
  assert "Masih ada racikan lain" in text


@pytest.mark.parametrize("rows", [
  [row()],
  [row(status="segera", perlu=1500, mulaiDalamHari=0)],
  [row(cukupHari=None, status="belum-hitung", isi=None)],
  [row(produkId=str(i), status="perlu", perlu=500 * i) for i in range(1, 8)],
])
def test_never_a_number_outside_the_konteks_except_whole_days(rows):
  konteks = {"saran": rows, "pengaturan": PENGATURAN}
  text = build_template_answer("data_produksi", konteks)[0]
  assert find_foreign_numbers(text, floors(konteks)) == []


def test_other_saran_shapes_still_use_the_generic_template():
  text, sumber = build_template_answer("data_produksi", {"saran": [{"produk": "Rempah Pagi", "buat": 2500}]})
  assert "Rempah Pagi" in text and "2.500" in text
  assert sumber == ["saran-produksi"]


def test_sources_stay_the_same():
  _, sumber = build_template_answer("data_produksi", {"saran": [row()], "pengaturan": PENGATURAN})
  assert sumber == ["saran-produksi", "pengaturan"]
