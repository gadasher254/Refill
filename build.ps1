Remove-Item .\build -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item .\dist -Recurse -Force -ErrorAction SilentlyContinue
& "C:\Users\gadas\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m PyInstaller .\drinks_depot.spec
pause
