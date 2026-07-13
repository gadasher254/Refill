import os, subprocess, sys
print("Building DrinksDepot executable...")
subprocess.call([sys.executable, "-m", "PyInstaller", "--clean", "drinks_depot.spec"])
print("Build finished! Check the 'dist' folder.")
