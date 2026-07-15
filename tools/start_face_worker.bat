@echo off
REM AutoHotel ???? Worker ????
REM ????: obb_tracking conda

echo ====================================
echo AutoHotel ???? Worker
echo ====================================

REM ?? conda ??
call conda activate obb_tracking

REM ??????
set AUTOHOTEL_API=http://localhost:8000/api

REM ?? Worker
python "E:\codeX\AutoHotel\backend\app\services\face_recognition\worker.py" %*

pause
