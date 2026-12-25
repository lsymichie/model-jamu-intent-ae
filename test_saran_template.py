import math

import pytest

from answer_templates import build_template_answer
from grounding import find_foreign_numbers

# The saran rows exactly as Express builds them (ai.repo.js buildKonteksProduksi + calculateSaran).
# test_direct_answers.py checks what each question gets; this file checks what never appears.


def row(**changes):
  data = {"produkId": "CI", "nama": "Jamu Kunyit Asam", "isi": 4500, "perkiraan30": 1768, "dalamProses": 0,
          "perHari": 58.93333333333333, "cukupHari": 76.35746606334843, "target": 1231.7066666666667,
          "batasSimpan": 1768, "perlu": 0, "mulaiDalamHari": 72, "status": "lebih"}
  data.update(changes)
  return data


PENGATURAN = {"gramPerSachet": 5, "kemasPerHari": 2500, "hariKerja": ["[dirahasiakan]", 4, 5], "masaSimpan": 30}


@pytest.mark.parametrize("rows", [[row()], [row(status="segera", perlu=1500, mulaiDalamHari=3)],
                                  [row(), row(produkId="X", nama="Jamu Rempah Pagi", status="perlu", perlu=500)]])
def test_no_raw_fields_long_decimals_or_settings(rows):
  text = build_template_answer("data_produksi", {"saran": rows, "pengaturan": PENGATURAN}, "kenapa perlu dibuat?")[0]
  for raw in ["58,93", "76,35", "1.231,7", "produk id", "per hari", "dirahasiakan", "Pengaturan", "batas simpan", "CI",
              "perkiraan30", "target"]:
    assert raw not in text


def test_many_products_cut_the_list_without_a_count():
  rows = [row(produkId=str(i), nama=f"Racikan {chr(65 + i)}", status="perlu", perlu=500, mulaiDalamHari=i) for i in range(7)]
  text = build_template_answer("data_produksi", {"saran": rows}, "racikan apa yang perlu dibuat?")[0]
  assert text.count("•") == 6  # five products and the "more" line
  assert "Masih ada racikan lain" in text


@pytest.mark.parametrize("rows", [
  [row()],
  [row(status="segera", perlu=1500, mulaiDalamHari=0)],
  [row(cukupHari=None, status="belum-hitung", isi=None)],
  [row(produkId=str(i), status="perlu", perlu=500 * i) for i in range(1, 8)],
])
def test_never_a_number_outside_the_konteks_except_whole_days(rows):
  konteks = {"saran": rows, "pengaturan": PENGATURAN}
  text = build_template_answer("data_produksi", konteks, "kenapa perlu dibuat?")[0]
  allowed = {**konteks, "_floors": [math.floor(r["cukupHari"]) for r in rows if r.get("cukupHari") is not None]}
  assert find_foreign_numbers(text, allowed) == []


def test_other_saran_shapes_still_use_the_generic_template():
  text, sumber = build_template_answer("data_produksi", {"saran": [{"produk": "Rempah Pagi", "buat": 2500}]})
  assert "Rempah Pagi" in text and "2.500" in text
  assert sumber == ["saran-produksi"]


def test_sources_stay_the_same():
  _, sumber = build_template_answer("data_produksi", {"saran": [row()], "pengaturan": PENGATURAN})
  assert sumber == ["saran-produksi", "pengaturan"]
