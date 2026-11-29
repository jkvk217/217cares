"""Copy an aapt2-linked APK and add classes.dex at its root."""
import sys
import zipfile

base_apk, dex_path, out_apk = sys.argv[1], sys.argv[2], sys.argv[3]

with zipfile.ZipFile(base_apk, "r") as src, zipfile.ZipFile(out_apk, "w", zipfile.ZIP_DEFLATED) as dst:
    for item in src.infolist():
        dst.writestr(item, src.read(item.filename))
    dst.write(dex_path, "classes.dex")

print("packaged", out_apk)
