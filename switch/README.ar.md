# تشغيل النظام الجديد (بعد موافقة سامي ونجاح التجربة والمراجعة فقط)
- التشغيل: نضع `switch/lesson-video.yml` في الفرع main تحت `.github/workflows/lesson-video.yml` (commit واحد). الجدولة ما تخدمش غير من main؛ الكود نفسه يتأخذ من فرع meaning.
- الإيقاف في خطوة وحدة: `gh api -X PUT repos/doat-ila-alkhair-org/doat-video/actions/workflows/lesson-video.yml/disable` (ولا زر Disable workflow في صفحة Actions). ما يتمحى والو.
- queue.yml القديم يبقى موقّف (disabled_manually منذ 26 ديسمبر، بكلمة سامي «وقّف القديم»).
- مجاني: مستودع عمومي + ubuntu-latest، ما ياكلش دقائق المنظمة الخاصة. بلا Claude: Gemini المجاني (والمفتاح سرّ في GitHub).
