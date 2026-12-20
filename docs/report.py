"""Generate the public report from reviewed text and synthetic browser captures."""
from pathlib import Path
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
ROOT=Path(__file__).resolve().parent
doc=Document()
s=doc.sections[0]
s.page_width=Inches(8.27)
s.page_height=Inches(11.69)
s.left_margin=s.right_margin=Inches(.88)
s.top_margin=s.bottom_margin=Inches(.91)
ink='132D3F'
green='125546'
def style(run,color,size,bold=False):
    run.font.name='Calibri'
    run.font.size=Pt(size)
    run.bold=bold
    run.font.color.rgb=RGBColor.from_string(color)
style(s.header.paragraphs[0].add_run('TIFFIN LANE     /     SYSTEM DESIGN STUDY                                          RELEASE  1.1'),green,10,True)
foot=s.footer.paragraphs[0]
style(foot.add_run('Independent educational prototype      /      Synthetic data                                    '),ink,10)
field=OxmlElement('w:fldSimple')
field.set(qn('w:instr'),'PAGE')
foot._p.append(field)
def title(section,name):
    if section!='01':doc.add_page_break()
    style(doc.add_paragraph().add_run(section+'     /     '+name.upper()),'934320',11,True)
def heading(text):
    style(doc.add_heading(level=1).add_run(text),green,24,True)
def body(text):
    p=doc.add_paragraph()
    p.paragraph_format.line_spacing=1.16
    style(p.add_run(text),ink,12)
def caption(text):
    style(doc.add_paragraph().add_run(text),green,10,True)
def table(rows):
    t=doc.add_table(rows=0,cols=len(rows[0]))
    for i,row in enumerate(rows):
        cells=t.add_row().cells
        for c,v in zip(cells,row):
            shade=OxmlElement('w:shd')
            shade.set(qn('w:fill'),green if not i else ('E9F3EE' if i%2 else 'F5F7F6'))
            c._tc.get_or_add_tcPr().append(shade)
            p=c.paragraphs[0]
            p.paragraph_format.space_before=Pt(5)
            p.paragraph_format.space_after=Pt(5)
            style(p.add_run(v),'FFFFFF' if not i else ink,11,i==0)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
title('01','Question and method')
heading('How does one meal reach three screens?')
body('A buyer confirms an order, a kitchen accepts it and a rider collects it. Each person needs different information. This study asks how the three views can stay consistent when a request is repeated or a device loses its connection.')
doc.add_picture(str(ROOT/'images/kitchen.png'),width=Inches(6.45))
caption('Figure 1. A synthetic order waiting for acceptance in the Bowl House kitchen.')
body('An earlier inspection of an Android 20.1.0 installation identified menu choices, search continuation data and order status labels. These observations suggest questions about server behaviour. They cannot establish which databases or algorithms the original platform uses.')
body('We built Tiffin Lane independently. Three Android WebViews connect to separate local ports on a computer. The backend checks the role and the right to view an order. The same interfaces run in desktop browsers.')
caption('Evidence guide: docs/Evidence.md     /     Implementation: backend/api/portals.py')
title('02','Consistency and recovery')
heading('Refunds and stock follow different rules')
body('Each customer reviews a quote tied to a basket revision. At confirmation, the service checks the owner and available portions again. A second request for the same quote must not create a second meal.')
table([('Scenario','Money returned','Portion restored'),('Cancel before cooking','Yes','Yes'),('Kitchen declines','Yes','Yes'),('Cancel during cooking','Yes','No')])
body('The first version of the test assumed that every refund would put food back on the menu. That would count a portion already being prepared as unused. The corrected test produced three charges, three refunds and a zero net balance.')
heading('When a connection fails')
body('The database records a pending notice with a change. An app that receives the notice asks for its latest view. We interrupted acknowledgement of two notices and restarted the service. Both notices cleared, with a single ticket, charge and stock deduction.')
body('A rider who releases a pickup loses the right to collect it. A new assignment requires a new arrival. In twelve races between collection and release, five collections and seven releases won. Every order was eventually delivered once.')
caption('Reproduction: tests/integration/reconcile.py, tests/integration/recovery.py, tests/integration/handoff_race.py')
title('03','Ranking and dispatch')
heading('When does a prediction help?')
body('We generated 48 markets with 60 fictional diners each. We hid one future choice for every diner and ranked 24 eligible restaurants using only earlier activity. The table gives the share of choices found among the first three suggestions.')
table([('Ranking method','Top-three hit rate'),('Nearest first','11.98%'),('Popularity','20.83%'),('Repeat purchases','27.53%'),('Hybrid','30.69%')])
body('The hybrid combined repeat orders, ingredient overlap, popularity and common buyers. Its gain over repeats was 3.16 percentage points. Resampling markets gave a 95% interval from 1.91 to 4.41 points. When tastes changed deliberately, the hybrid hit only 7.29%. Users can switch to a different ordering.')
heading('Choosing a rider')
body('We score pairs using road time, remaining cooking time and the cost of waiting. An assignment solver matched the minimum cost in 500 small tables checked exhaustively. A low score is useful only when the estimates reflect the trip.')
body('In a separate grid with deliberately reversed prep forecasts, using half the estimated spare time cut the loss against nearest first from 15.4 to 8.8 seconds per order. The app limits that precaution to automatic estimates with fewer than three examples.')
caption('Methods and uncertainty: benchmarks/Study.md. All results are simulated.')
title('04','Release checks')
heading('A shared shop under contention')
body('The original 1.0 benchmark used a fresh clone. Sixty-four simultaneous buyers competed for one dish. The test reconciled receipts, kitchen tickets and inventory after the kitchen refused the test orders.')
table([('Supply','Accepted','Median checkout','95th percentile'),('80 portions','64 of 64','1,278 ms','2,086 ms'),('17, cache off','17 of 64','885.5 ms','1,228 ms')])
body('The two runs changed both supply and cache availability. The faster second run cannot establish a benefit from disabling caching. These figures describe one machine and one workload.')
p=doc.add_paragraph()
for name in ('home-390','rider-trip','tracking'):
    p.add_run().add_picture(str(ROOT/('images/'+name+'.png')),height=Inches(3.65))
    p.add_run('   ')
caption('Figure 2. Customer discovery, rider handoff and post-pickup tracking. Map © OpenStreetMap contributors, ODbL 1.0.')
body('The browser exercise used simulated coordinates. The Android packages still need physical testing for USB reconnection, location permission prompts and WebView behaviour. No production payment or live commercial delivery was involved.')
caption('Checks: tests/integration/load.py and docs/Testing.md. Map licence: apps/customer/map/Attribution.md.')
doc.core_properties.title='Tiffin Lane | A food delivery systems study'
doc.core_properties.author='Tiffin Lane study'
doc.save(ROOT/'Tiffin-Lane.docx')
