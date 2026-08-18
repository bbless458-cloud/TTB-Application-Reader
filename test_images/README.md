# Bundled evaluation PDFs

These TTB F 5100.31 PDFs ship with the project for demonstration and benchmarking. They appear in the web UI **Sample PDFs** dropdown.

| File | Product | Expected outcome |
|------|---------|------------------|
| `Hudson_Valley_IPA_TTB_Completed_Text_and_Image_Labels.pdf` | Malt beverage (IPA) | **Approved** — all fields match |
| `Sierra_Ridge_Cabernet_TTB_Completed_Text_and_Image_Labels.pdf` | Wine | **Approved** — 14.5% ABV verified |
| `TTB-2016-0011-0018_attachment_1(1).pdf` | Import wine | **Approved** — importer line + France on label |
| `Cascadia_Rye_Whiskey_TTB_Completed_Text_and_Image_Labels.pdf` | Distilled spirits | **Not approved** — app missing ABV; label shows 90 proof |
| `Rocky_Mountain_Creme_de_Menthe_TTB_Completed_Text_and_Image_Labels.pdf` | Distilled spirits | **Not approved** — label reads 25% ABV; app form missing ABV |
| `Sunset_Coast_Rum_TTB_Completed_Text_and_Image_Labels.pdf` | Distilled spirits | **Not approved** — label reads 40% ABV; app form missing ABV |

Run the benchmark:

```powershell
python scripts/benchmark.py --verbose
```

Add your own PDFs here or in `samples/` — restart the app to refresh the dropdown.
