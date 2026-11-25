"""Correct source notes and rebuild readable HTML, TXT, and PDF lecture editions.

Run from the repository root: python3 improve_lectures.py [--pdf]
Only verified factual corrections are applied to DOCX text; embedded figures stay intact.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).parent
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
V = '{urn:schemas-microsoft-com:vml}'
REL = '{http://schemas.openxmlformats.org/package/2006/relationships}'
TEXT = re.compile(r'(<w:t(?:\s+[^>]*)?>)(.*?)(</w:t>)', re.S)
PARA = re.compile(r'<w:p(?:\s+[^>]*)?>.*?</w:p>', re.S)

# Each key identifies one paragraph. The replacement is the full revised paragraph.
CORRECTIONS = {
    'lecture-1.docx': {
        'سیستم عامل (Operating system-OS) چیست:سیستم عامل برنامه ای است': 'سیستم‌عامل (Operating System یا OS) نرم‌افزاری است که اجرای برنامه‌ها را هماهنگ می‌کند و میان برنامه‌ها و سخت‌افزار واسط می‌شود. سه هدف مهم آن آسان‌تر کردن استفاده از رایانه، بهره‌برداری کارآمد از منابع و فراهم کردن امکان توسعهٔ خدمات در آینده است.',
        'بعضی از این برنامه ها را برنامه های سودمند (Utility software)': 'برنامه‌های سودمند، مانند ابزار مدیریت فایل، و کتابخانه‌های نرم‌افزاری به انجام کارهای تکراری کمک می‌کنند. ماشین‌حساب یا ویرایشگر متن نمونهٔ برنامهٔ کاربردی‌اند و لزوماً ابزار سیستمی یا بخشی از هسته نیستند.',
    },
    'Lecture-2-1.docx': {
        'در این روش هیچ حافظه اشتراکی وجود ندارد': 'در پردازش نامتقارن، پردازنده‌ها نقش‌های متفاوتی دارند و معمولاً یک پردازنده کارها را مدیریت می‌کند. این تقسیم نقش به‌تنهایی به معنی نبود حافظهٔ مشترک نیست.',
        'سیستم عامل بی درنگ ، نوعی از سیستم عامل های همه منظوره': 'سیستم‌عامل بلادرنگ باید نتیجهٔ لازم را در مهلت زمانی تعیین‌شده ارائه کند. در بلادرنگ سخت، از دست رفتن مهلت خطای سیستم است؛ در بلادرنگ نرم، کیفیت خدمت کاهش می‌یابد. بلادرنگ بودن لزوماً به معنی همه‌منظوره بودن سیستم‌عامل نیست.',
        'سیستم کاملا از دید کاربر شفاف است': 'در سیستم توزیع‌شده، میزان پنهان بودن مکان منابع و تعداد ماشین‌ها به طراحی آن بستگی دارد. بعضی سامانه‌ها این جزئیات را از کاربر پنهان می‌کنند و بعضی دیگر آن‌ها را آشکار می‌گذارند.',
    },
    'Lecture-3.docx': {
        'هدف چند برنامه ای این است که همیشه چندین فرایند در حال اجرا باشند': 'در سیستم تک‌پردازنده‌ای، در هر لحظه فقط یک فرایند از CPU استفاده می‌کند. چندبرنامگی چند فرایند را در حافظه نگه می‌دارد تا وقتی یکی منتظر I/O شد، فرایند دیگری اجرا شود و بهره‌وری پردازنده افزایش یابد.',
        'به زبان دیگر زمانی که یک پردازه در حال اجراست اگر زمانبندی از نوع با قبضه کردن': 'در زمان‌بندی وقفه‌پذیر، سیستم‌عامل می‌تواند CPU را از فرایند در حال اجرا بگیرد و آن را به حالت آماده برگرداند. حالت انتظار زمانی است که فرایند منتظر رویدادی مانند پایان I/O باشد.',
        'یادداشت: در لینوکس وقفه های 1-18': 'شمارهٔ بردارهای وقفه و استثنا به معماری پردازنده و پیکربندی سیستم وابسته است؛ نباید یک بازهٔ عددی را قانون عمومی همهٔ سامانه‌های لینوکس دانست.',
        '2. وقفه‌های داخلی (Internal Interrupts-Trap)': '۲. استثناهای داخلی (Exception/Trap): در پی اجرای دستور رخ می‌دهند؛ تقسیم بر صفر و خطای صفحه دو نمونه‌اند. پر شدن حافظه به خودی خود مثال دقیقی از تلهٔ داخلی نیست.',
    },
    'Lecture-2-2.docx': {
        'ساده ترین ساختار برای سیستم عامل است. در این ساختار واسط ها': 'در ساختار یکپارچه (Monolithic)، خدمات اصلی سیستم‌عامل در فضای هسته اجرا می‌شوند و می‌توانند مستقیماً با یکدیگر تعامل کنند. یکپارچه بودن به معنی دسترسی آزاد برنامهٔ کاربر به سخت‌افزار نیست؛ چنین دسترسی‌ای در نمونه‌های قدیمیِ بدون حفاظت کافی، مانند MS-DOS، دیده می‌شد.',
        'لینک کردن به سرویس ها به طور پویا، ویژگی های جدیدی را مستقیما به هسته اضافه می کند': 'پیمانهٔ بارشدنی هسته می‌تواند بدون بازسازی و راه‌اندازی دوبارهٔ کل هسته، قابلیت‌هایی مانند گردانندهٔ دستگاه یا سیستم فایل را اضافه کند. سازگاری پیمانه با نسخه و رابط هسته همچنان باید بررسی شود.',
        'در سیستم عامل MacOSX که برای کمپانی اپل بود سیستم عامل مک با لینوکس ترکیب شده بود': 'macOS بر هستهٔ XNU مبتنی است که مؤلفه‌هایی از Mach و BSD را ترکیب می‌کند. این سیستم‌عامل بر پایهٔ Linux ساخته نشده است و حرف X در نام Mac OS X به معنی Linux نیست.',
    },
    'Lecture-4.docx': {
        'اگر فرایندها به ترتیب p1, p3 ,p2': 'اگر دو فرایند کوتاه‌تر پیش از P1 اجرا شوند، برای مثال به ترتیب P2، P3، P1، نتیجهٔ نمودار گانت و میانگین زمان انتظار به صورت زیر خواهد بود:',
        'گرچه الگوریتم SJF بهینه است اما نمی‌تواند در سطح زمانبندی کوتاه مدت': 'SJF با دانستن طول انفجار بعدی CPU می‌تواند میانگین انتظار را برای مجموعه‌ای از کارهای آماده کمینه کند. این طول معمولاً از پیش دقیق معلوم نیست؛ زمان‌بند کوتاه‌مدت می‌تواند آن را از رفتار قبلی فرایند تخمین بزند و بر اساس تخمین تصمیم بگیرد.',
    },
    'Lecture-5.docx': {
        'اگر پردازنده بخواهد بیش از یک کوانتوم زمانی به فرایند در حال اجرا اختصاص یابد': 'اگر فرایند پس از پایان برش زمانی هنوز به CPU نیاز داشته باشد، تایمر وقفه ایجاد می‌کند. سیستم‌عامل زمینهٔ فرایند را ذخیره می‌کند، آن را به انتهای صف آماده می‌فرستد و فرایند بعدی را انتخاب می‌کند.',
        'هر فرایند 1/n زمان پردازنده را حداکثر در واحد زمانی': 'اگر n فرایند همواره آماده باشند و طول برش زمانی q باشد، هر فرایند در هر دور حداکثر q واحد زمان CPU می‌گیرد. در مدل ساده و بدون سربار جابه‌جایی، انتظار تا نوبت بعدی حداکثر حدود (n−1)q است؛ ورود کار تازه یا توقف برای I/O این برآورد را تغییر می‌دهد.',
        'زمانبند صف چند سطحی بازخوردی، متداول‌ترین الگوریتم زمانبندی پردازنده است': 'صف چندسطحی بازخوردی یکی از الگوهای شناخته‌شدهٔ زمان‌بندی پردازنده است. رفتار آن به تعداد صف‌ها، الگوریتم هر صف، برش‌های زمانی و قواعد جابه‌جایی فرایندها بستگی دارد.',
    },
    'Lecture-6.docx': {
        'از آن جایی که ظرفیت حافظه پنهان نسبت به حافظه اصلی': 'چون ظرفیت کش از حافظهٔ اصلی کمتر است، هنگام پر بودن کش باید برای دادهٔ تازه جا باز شود. برخی ایده‌های سیاست جایگزینی، مانند LRU، میان کش و صفحه‌بندی مشترک‌اند؛ اما واحد داده، سخت‌افزار و هزینهٔ دسترسی آن‌ها یکسان نیست.',
        'صفحه (Page) در حافظه اصلی (RAM)': 'صفحه (Page) بلوکی با اندازهٔ ثابت در فضای آدرس منطقی فرایند است. حافظهٔ فیزیکی به قاب‌های هم‌اندازه (Frame) تقسیم می‌شود و جدول صفحه، صفحهٔ منطقی را به قاب فیزیکی نگاشت می‌کند. اندازهٔ رایج صفحه می‌تواند ۴ کیلوبایت باشد، اما به معماری و پیکربندی بستگی دارد.',
    },
    'Lecture-7.docx': {
        'قطعه‌بندی Segmentation  در حافظه سیستم عامل به معنای تقسیم بخش‌های حافظه رایانه': 'قطعه‌بندی (Segmentation) فضای آدرس منطقی یک برنامه را به قطعه‌های معنادار و با طول متغیر، مانند کد، داده و پشته، تقسیم می‌کند. جدول قطعه با پایه و حد هر قطعه، نگاشت به حافظهٔ فیزیکی و کنترل دسترسی را ممکن می‌سازد.',
        'در سیستم عامل، قطعه‌بندی حافظه توسط بخش مدیریت حافظه (Memory Unit Management)MMU': 'واحد مدیریت حافظه (Memory Management Unit یا MMU) سخت‌افزاری است که در ترجمه و بررسی آدرس‌ها نقش دارد. سیاست تخصیص و آزادسازی حافظه را سیستم‌عامل مدیریت می‌کند.',
        '<آفست D=displacement و شماره صفحه p=pageNumber  >': 'آدرس منطقی در قطعه‌بندی: (شمارهٔ قطعه s، آفست d). در صفحه‌بندی از (شمارهٔ صفحه p، آفست d) استفاده می‌شود.',
        'شماره‌ی قطعه که باs  نمایش داده می‌شود': 'شمارهٔ قطعه s اندیس جدول قطعه و d آفست آن است. آدرس فقط وقتی معتبر است که ۰ ≤ d < حد قطعه باشد؛ سپس آدرس فیزیکی از جمع پایهٔ قطعه و d به دست می‌آید. در غیر این صورت، خطای دسترسی رخ می‌دهد.',
        'Paging در سیستم عامل،  یک روش مدیریت حافظه است که در آن حافظه فیزیکی سیستم به صورت صفحات': 'در صفحه‌بندی، فضای آدرس منطقی به صفحه‌ها (pages) و حافظهٔ فیزیکی به قاب‌های هم‌اندازه (frames) تقسیم می‌شود. جدول صفحه، هر صفحه را به یک قاب نگاشت می‌کند؛ اندازهٔ صفحه و قاب برابر است.',
        'لذا آدرس منطقی صفر به آدرس فیزیکی': 'پس آدرس منطقی ۰ به آدرس فیزیکی ۲۰ و آدرس منطقی ۳ به آدرس فیزیکی ۲۳ نگاشت می‌شود. آدرس منطقی ۴، صفحهٔ ۱ و آفست ۰ دارد و با قرار گرفتن صفحهٔ ۱ در قاب ۶، به آدرس فیزیکی ۲۴ نگاشت می‌شود. در این مثال آدرس منطقی ۱۳ به آدرس فیزیکی ۹ نگاشت می‌شود.',
        'آدرس منطقی 3 (صفحه صفر، آفست 3)': 'برای صفحه‌ای با اندازهٔ ۴ بایت، آفست از دو بیت کم‌ارزش آدرس به دست می‌آید. آدرس منطقی ۱۳ در صفحهٔ ۳ و آفست ۱ است؛ اگر صفحهٔ ۳ در قاب ۲ باشد، آدرس فیزیکی آن ۲ × ۴ + ۱ = ۹ خواهد بود.',
    },
    'Lecture-8.docx': {
        'در این فصل، روش‌هایی را توصیف می‌کنیم که سیستم عامل می‌تواند برای جلوگیری از بن بست': 'در این فصل روش‌های پیشگیری، اجتناب، تشخیص و بازیابی بن‌بست را بررسی می‌کنیم. شیوهٔ برخورد با بن‌بست به نوع سیستم و منبع بستگی دارد؛ بعضی محدودیت‌ها را سیستم‌عامل اعمال می‌کند و در بسیاری از برنامه‌ها، رعایت ترتیب درخواست منابع بر عهدهٔ برنامه‌نویس است.',
    },
}

IMAGE_REPLACEMENTS = {
    'Lecture-2-1.docx': {
        'word/media/image7.jpeg': ROOT / 'course-diagrams/smp-amp-roles.jpeg',
        'word/media/image8.jpeg': ROOT / 'course-diagrams/smp-amp-comparison.jpeg',
    },
}

IMAGE_ALTS = {
    'Lecture-2-1.docx': {
        'rId13': 'مقایسهٔ نقش پردازنده‌ها در SMP و AMP؛ حافظهٔ مشترک در هر دو ممکن است',
        'rId14': 'مقایسهٔ SMP و AMP بر اساس نقش پردازنده‌ها، بدون نسبت دادن نوع حافظه به یکی از آن‌ها',
    },
}

DIAGRAMS = {
    'lecture-1.docx': ('لایه‌های ساده‌شدهٔ سیستم', ['برنامهٔ کاربر', 'خدمات سیستم‌عامل', 'سخت‌افزار']),
    'Lecture-2-1.docx': ('گونه‌های اجرای کار', ['دسته‌ای: اجرای صف کارها', 'تعاملی: پاسخ به کاربر', 'بلادرنگ: رعایت مهلت']),
    'Lecture-2-2.docx': ('مسیر یک درخواست از برنامه', ['برنامهٔ کاربر', 'فراخوان سیستمی', 'هسته', 'دستگاه']),
    'Lecture-3.docx': ('یک مسیر ممکن برای حالت‌های فرایند', ['جدید', 'آماده', 'اجرا', 'انتظار I/O', 'آماده', 'اجرا', 'پایان']),
    'Lecture-4.docx': ('نمونهٔ ترتیب اجرای SJF', ['P2 · ۰–۳', 'P3 · ۳–۶', 'P1 · ۶–۳۰']),
    'Lecture-5.docx': ('نمونهٔ نوبت‌گردشی با برش زمانی ۲', ['P1 · ۲', 'P2 · ۲', 'P1 · ۲', 'P2 · ۱', 'P1 · ۱']),
    'Lecture-6.docx': ('سلسله‌مراتب سادهٔ حافظه', ['ثبات', 'کش', 'حافظهٔ اصلی', 'فضای ذخیره‌سازی']),
    'Lecture-7.docx': ('دو شکل آدرس منطقی', ['قطعه: شمارهٔ قطعه + آفست', 'جدول قطعه: پایه و حد', 'صفحه: شمارهٔ صفحه + آفست', 'جدول صفحه: شمارهٔ قاب']),
    'Lecture-8.docx': ('نمونهٔ چرخهٔ انتظار', ['P1', 'درخواست R2', 'P2', 'درخواست R1', 'P1']),
}


def patch_docx(path: Path) -> int:
    corrections = CORRECTIONS.get(path.name, {})
    replacements = {name: file.read_bytes() for name, file in IMAGE_REPLACEMENTS.get(path.name, {}).items()}
    if not corrections and not replacements:
        return 0
    with ZipFile(path) as source:
        xml = source.read('word/document.xml').decode('utf-8')
        payloads = [(item, source.read(item.filename)) for item in source.infolist()]
    hits = {key: 0 for key in corrections}

    def revise(match: re.Match[str]) -> str:
        part = match.group(0)
        plain = html.unescape(''.join(m.group(2) for m in TEXT.finditer(part)))
        for key, replacement in corrections.items():
            if key in plain:
                hits[key] += 1
                matches = list(TEXT.finditer(part))
                if not matches:
                    raise ValueError(f'No text run for {key}')
                first = True
                def replace_text(m: re.Match[str]) -> str:
                    nonlocal first
                    value = html.escape(replacement, quote=False) if first else ''
                    first = False
                    return m.group(1) + value + m.group(3)
                return TEXT.sub(replace_text, part)
        return part

    updated = PARA.sub(revise, xml)
    if any(count > 1 for count in hits.values()):
        raise ValueError(f'Ambiguous correction in {path}: {hits}')
    changed = sum(hits.values())
    def normalize_revised_run(match: re.Match[str]) -> str:
        part = match.group(0)
        plain = html.unescape(''.join(m.group(2) for m in TEXT.finditer(part)))
        if not any(replacement in plain for replacement in corrections.values()):
            return part
        def plain_first_run(run: re.Match[str]) -> str:
            value = run.group(0)
            return re.sub(r'<w:(?:b|i|u|highlight|shd)(?:\s+[^>]*)?\s*/>', '', value)
        return re.sub(r'<w:r(?:\s+[^>]*)?>.*?</w:r>', plain_first_run, part, count=1, flags=re.S)

    updated = PARA.sub(normalize_revised_run, updated)
    for rid, description in IMAGE_ALTS.get(path.name, {}).items():
        def describe_image(match: re.Match[str]) -> str:
            paragraph = match.group(0)
            if f'r:embed="{rid}"' not in paragraph:
                return paragraph
            def set_description(tag_match: re.Match[str]) -> str:
                tag = re.sub(r'\sdescr="[^"]*"', '', tag_match.group(0))
                return tag[:-2] + f' descr="{html.escape(description, quote=True)}"/>'
            return re.sub(r'<wp:docPr\b[^>]*/>', set_description, paragraph, count=1)
        updated = PARA.sub(describe_image, updated)
    changed_media = any(data != replacements.get(item.filename, data) for item, data in payloads)
    if updated == xml and not changed_media:
        return 0
    temp = path.with_suffix('.docx.tmp')
    from zipfile import ZIP_DEFLATED
    with ZipFile(temp, 'w') as target:
        for item, data in payloads:
            target.writestr(item, updated.encode('utf-8') if item.filename == 'word/document.xml' else replacements.get(item.filename, data))
    temp.replace(path)
    return changed


def image_refs(node: ET.Element, relations: dict[str, str]) -> list[tuple[str, str]]:
    refs = []
    for element in node.iter():
        rid = element.get(R + 'embed') if element.tag == A + 'blip' else element.get(R + 'id') if element.tag == V + 'imagedata' else None
        if rid and rid in relations:
            refs.append((rid, relations[rid]))
    return refs


def paragraph_text(node: ET.Element) -> str:
    return ''.join(x.text or '' for x in node.iter(W + 't')).strip()


def html_for_doc(path: Path) -> None:
    with ZipFile(path) as z:
        document = ET.fromstring(z.read('word/document.xml'))
        relroot = ET.fromstring(z.read('word/_rels/document.xml.rels'))
        relations = {x.get('Id'): x.get('Target') for x in relroot.findall(REL + 'Relationship')}
        media = {name: z.read(name) for name in z.namelist() if name.startswith('word/media/')}
    assets = path.parent / 'web-assets'
    assets.mkdir(exist_ok=True)
    sections = []
    text_lines = []
    image_count = 0
    heading_count = 0
    body = document.find(W + 'body')
    assert body is not None
    for node in body:
        if node.tag == W + 'tbl':
            rows = []
            for row in node.findall(W + 'tr'):
                cells = []
                values = []
                for cell in row.findall(W + 'tc'):
                    value = ' '.join(paragraph_text(p) for p in cell.iter(W + 'p')).strip()
                    values.append(value)
                    cells.append('<td>' + html.escape(value) + '</td>')
                rows.append('<tr>' + ''.join(cells) + '</tr>')
                text_lines.append(' | '.join(values))
            if rows:
                sections.append('<div class="table-scroll"><table>' + ''.join(rows) + '</table></div>')
            continue
        if node.tag != W + 'p':
            continue
        value = paragraph_text(node)
        if value:
            text_lines.append(value)
            sizes = [int(x.get(W + 'val', '0')) for x in node.iter(W + 'sz')]
            is_bold = any(x.tag == W + 'b' and x.get(W + 'val', '1') != '0' for x in node.iter())
            if len(text_lines) == 1:
                tag = 'h1'
            elif is_bold and max(sizes or [0]) >= 46 and len(value) < 135:
                tag = 'h2'; heading_count += 1
            elif is_bold and len(value) < 75 and not value.endswith(('.', '،', ':')):
                tag = 'h3'
            else:
                tag = 'p'
            lang = ' lang="en" dir="ltr"' if sum(c.isascii() and c.isalpha() for c in value) > len(value) * .55 else ''
            sections.append(f'<{tag}{lang}>' + html.escape(value) + f'</{tag}>')
        for rid, target in image_refs(node, relations):
            name = target.split('/')[-1]
            member = 'word/media/' + name
            if member not in media:
                continue
            image_count += 1
            outname = path.stem + '-' + name
            (assets / outname).write_bytes(media[member])
            alt = IMAGE_ALTS.get(path.name, {}).get(rid, f'شکل {image_count} از {path.stem}')
            sections.append(f'<figure class="source-figure"><img src="web-assets/{quote(outname)}" alt="{html.escape(alt)}" loading="lazy"><figcaption>شکل {image_count} از جزوهٔ اصلی</figcaption></figure>')
    if path.name in DIAGRAMS:
        title, boxes = DIAGRAMS[path.name]
        connector = '</span><span class="diagram-arrow" aria-hidden="true">←</span><span class="diagram-node">'
        if path.name in ('Lecture-2-1.docx', 'Lecture-7.docx'):
            connector = '</span><span class="diagram-node">'
        nodes = '<span class="diagram-node">' + connector.join(html.escape(x) for x in boxes) + '</span>'
        diagram = f'<figure class="concept" role="img" aria-label="{html.escape(title)}"><figcaption>{html.escape(title)}</figcaption><div class="diagram-flow">{nodes}</div></figure>'
        sections.insert(1, diagram)
    session = path.parent.name.split('-')[-1]
    part = path.stem.split('-')[-1] if path.parent.name == 'Lecture-2' else None
    label = f'جلسهٔ {session}' + (f' · بخش {part}' if part else '')
    page = f'''<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="متن کامل {html.escape(label)} درس سیستم‌عامل با شکل‌ها و توضیح‌های اصلاح‌شده"><title>{html.escape(label)} | درس سیستم‌عامل</title><link rel="stylesheet" href="../lecture.css"></head><body><a class="skip" href="#lesson">رفتن به متن درس</a><header class="mast"><div class="shell"><a href="../index.html">← فهرست درس</a><span>درس سیستم‌عامل · {html.escape(label)}</span></div></header><div class="shell layout"><aside class="sidebar"><strong>مطالعهٔ این جلسه</strong><p>متن و شکل‌های جزوهٔ اصلی با چیدمان خواناتر و اصلاحات محتوایی.</p><a href="{quote(path.name)}">فایل Word</a><a href="{quote(path.stem)}.pdf">نسخهٔ PDF</a><a href="{quote(path.stem)}.txt">متن ساده</a><a href="../course.html#lecture-{path.parent.name.split('-')[-1]}">خلاصه و تمرین</a></aside><main id="lesson" class="lesson">{''.join(sections)}<nav class="end-nav"><a href="../index.html">بازگشت به فهرست جلسات</a></nav></main></div></body></html>'''
    (path.parent / (path.stem + '.htm')).write_text(page, encoding='utf-8')
    (path.parent / (path.stem + '.txt')).write_text('\n\n'.join(text_lines) + '\n', encoding='utf-8')
    print(f'{path}: {len(text_lines)} text paragraphs, {image_count} figures, {heading_count} headings')


def make_pdf(path: Path, chrome: str) -> None:
    source = (path.parent / (path.stem + '.htm')).resolve().as_uri()
    target = (path.parent / (path.stem + '.pdf')).resolve()
    subprocess.run([chrome, '--headless', '--disable-gpu', '--no-first-run', '--no-pdf-header-footer', f'--print-to-pdf={target}', source], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--pdf', action='store_true', help='Rebuild PDFs with Chrome')
    args = parser.parse_args()
    chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    for path in sorted(ROOT.glob('Lecture-*/*.docx')):
        changed = patch_docx(path)
        html_for_doc(path)
        if args.pdf:
            make_pdf(path, chrome)
        print(f'  corrected {changed} source paragraphs')


if __name__ == '__main__':
    main()
