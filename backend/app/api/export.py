"""数据导出 API —— Excel 报表"""
import io
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import Booking, BookingStatus
from app.api.auth import require_auth
from app.models.models import Staff

router = APIRouter(prefix="/api/export", tags=["数据导出"])

@router.get("/bookings")
async def export_bookings(
    status: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    _: Staff = Depends(require_auth)
):
    """导出订单为 Excel"""
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

    q = select(Booking).options(
        selectinload(Booking.guest),
        selectinload(Booking.room)
    )
    if status:
        try: q = q.where(Booking.status == BookingStatus(status))
        except ValueError: pass
    q = q.order_by(Booking.created_at.desc()).limit(5000)
    result = await db.execute(q)
    bookings = result.scalars().all()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "订单报表"

    header_font = Font(bold=True, size=11)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font_white = Font(bold=True, size=11, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )

    headers = ["订单号", "客人姓名", "身份证号", "手机号", "房间号", "来源", "状态",
               "预计入住", "预计退房", "实际入住", "实际退房", "房费", "押金", "总价", "备注"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font_white
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border

    status_map = {"checked_in": "已入住", "checked_out": "已退房", "pending": "待确认",
                  "confirmed": "已确认", "cancelled": "已取消", "no_show": "未到"}
    source_map = {"walk_in": "散客", "meituan": "美团", "fliggy": "飞猪", "ctrip": "携程"}

    for row, b in enumerate(bookings, 2):
        data = [
            b.booking_no, b.guest.name if b.guest else "", b.guest.id_card_number if b.guest else "",
            b.guest.phone if b.guest else "", b.room.room_number if b.room else "",
            source_map.get(b.source.value if hasattr(b.source, 'value') else str(b.source), str(b.source)),
            status_map.get(b.status.value if hasattr(b.status, 'value') else str(b.status), str(b.status)),
            b.expected_check_in.strftime("%Y-%m-%d %H:%M") if b.expected_check_in else "",
            b.expected_check_out.strftime("%Y-%m-%d %H:%M") if b.expected_check_out else "",
            b.check_in_time.strftime("%Y-%m-%d %H:%M") if b.check_in_time else "",
            b.check_out_time.strftime("%Y-%m-%d %H:%M") if b.check_out_time else "",
            b.room_price or 0, b.deposit or 0, b.total_price or 0, b.remark or ""
        ]
        for col, val in enumerate(data, 1):
            cell = ws.cell(row=row, column=col, value=val)
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='center')

    ws.column_dimensions['A'].width = 18
    for col in ['B', 'C', 'D', 'E', 'F', 'G', 'L', 'M', 'N']:
        ws.column_dimensions[col].width = 14
    for col in ['H', 'I', 'J', 'K']:
        ws.column_dimensions[col].width = 18
    ws.column_dimensions['O'].width = 30

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    from urllib.parse import quote
    timestamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d_%H%M%S")
    filename_ascii = f"Booking_Report_{timestamp}.xlsx"
    encoded_filename = quote(f"Booking_Report_{timestamp}.xlsx")
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename={filename_ascii}; filename*=UTF-8''{encoded_filename}"
        }
    )
