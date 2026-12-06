@echo off
where node >nul 2>nul || (echo Node.js belum terpasang. Pasang LTS dari nodejs.org lalu jalankan lagi. & pause & exit /b)
if not exist node_modules call npm install
call npx remotion render Main out\galata-draft.mp4 --gl=angle --scale=0.5
echo Selesai: out\galata-draft.mp4 (draft 960x540). Untuk final 1080p: npm run render
pause
