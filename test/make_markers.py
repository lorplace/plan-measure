# Synthetic PDF with Nuco-style circles and Hilti-style squares (no client data).
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch

c = canvas.Canvas('test/sample-markers.pdf', pagesize=(17 * inch, 11 * inch))
c.setStrokeColorRGB(0.45, 0.45, 0.45)
c.setLineWidth(1.2)
c.rect(72, 72, 15 * inch, 9 * inch)
# Nuco-style filled black circles
c.setStrokeColorRGB(0, 0, 0)
c.setFillColorRGB(0, 0, 0)
for x, y, r in [(200, 500, 4), (320, 500, 4), (440, 500, 5)]:
    c.circle(x, y, r, stroke=0, fill=1)
# Hilti-style amber squares. At 1/4"=1'-0", 6" real = 9 pt.
c.setStrokeColorRGB(0.72, 0.63, 0.0)
c.setFillColorRGB(0.72, 0.63, 0.0)
for x, y, s in [(200, 360, 9), (320, 360, 9), (440, 360, 14)]:
    c.rect(x - s / 2, y - s / 2, s, s, stroke=1, fill=1)
c.setFillColorRGB(0, 0, 0)
c.setFont('Helvetica', 12)
c.drawString(72, 740, 'SYNTHETIC MARKERS - NUCO CIRCLES AND HILTI SQUARES')
c.save()
print('ok')
