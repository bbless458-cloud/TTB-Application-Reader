# Project Approach

**Author:** Braeden  
**Repository:** https://github.com/bbless458-cloud/TTB-Application-Reader

---

Outsourced Cursor to create the framework and general source code to start including the OCR model used.

1. **Built the initial framework** — Used Cursor to set up the Python project, Gradio UI, PDF parsing, and EasyOCR for reading label artwork locally.

2. **Implemented TTB regulations one by one** — Added each required field (brand, class/type, net contents, ABV, name & address, government warning, etc.) with OCR extraction and checklist comparison per TTB rules.

3. **Created test samples from a real application** — Started from a real TTB PDF and built multiple test files in `test_images/`, changing some to be correct/approvable and others to include intentional errors.

4. **Refined OCR and field matching** — Iteratively improved how the app reads applications and labels, including garbled text patterns, back-label warnings, ABV vs proof handling, and targeted field/number checks on label artwork.

5. **Cleaned up and packaged for submission** — Used Cursor to condense the code, add setup/run scripts and documentation, and upload everything to GitHub.

---

**To run:** `setup.bat` → `run.bat` → open http://127.0.0.1:7860
