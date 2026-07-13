# download_assets.py
"""Downloads Bootstrap files for offline use. Run once."""
import os
import urllib.request

FILES = {
    'static/css/bootstrap.min.css':
        'https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css',
    'static/js/bootstrap.bundle.min.js':
        'https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js',
    'static/css/bootstrap-icons.css':
        'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/bootstrap-icons.css',
    'static/fonts/bootstrap-icons.woff2':
        'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/fonts/bootstrap-icons.woff2',
    'static/fonts/bootstrap-icons.woff':
        'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.1/font/fonts/bootstrap-icons.woff',
}


def download_all():
    print("Downloading offline assets...\n")
    for local_path, url in FILES.items():
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        print(f"  → {local_path}")
        try:
            urllib.request.urlretrieve(url, local_path)
        except Exception as e:
            print(f"    ❌ Failed: {e}")
            continue
        print(f"    ✅ Done")

    # Fix the icon CSS to point to local fonts folder
    icon_css = 'static/css/bootstrap-icons.css'
    if os.path.exists(icon_css):
        with open(icon_css, 'r', encoding='utf-8') as f:
            content = f.read()
        # Replace remote font URLs with local ones
        content = content.replace('./fonts/', '../fonts/')
        with open(icon_css, 'w', encoding='utf-8') as f:
            f.write(content)
        print("\n  ✅ Fixed icon font paths for local use.")

    print("\n🎉 All assets downloaded! Ready for offline use.")


if __name__ == '__main__':
    download_all()