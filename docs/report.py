"""Regenerate the academic report from the study results and Android captures."""
from pathlib import Path
import sys
from docx import Document
from docx.shared import Inches,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT=Path(__file__).resolve().parent
doc=Document()
s=doc.sections[0]
s.page_width=Inches(8.27)
s.page_height=Inches(11.69)
s.left_margin=s.right_margin=Inches(.9)
s.top_margin=Inches(.9)
s.bottom_margin=Inches(.85)
s.header_distance=s.footer_distance=Inches(.43)
ink='172F38'
green='115543'
muted='405962'
rust='904320'
def fmt(run,size=12,color=ink,bold=False):
    run.font.name='Calibri'
    run.font.size=Pt(size)
    run.font.color.rgb=RGBColor.from_string(color)
    run.bold=bold
    return run
normal=doc.styles['Normal']
normal.font.name='Calibri'
normal.font.size=Pt(12)
normal.paragraph_format.line_spacing=1.14
normal.paragraph_format.space_after=Pt(7)
def edge(p,left,right):
    p.style=doc.styles['Normal']
    p.paragraph_format.tab_stops.add_tab_stop(Inches(6.45),WD_TAB_ALIGNMENT.RIGHT)
    fmt(p.add_run(left+'\t'+right),10,green,True)
edge(s.header.paragraphs[0],'TIFFIN LANE','FOOD DELIVERY SYSTEMS STUDY')
foot=s.footer.paragraphs[0]
edge(foot,'Ayushman Ghosh, IIIT Pune','Page ')
field=OxmlElement('w:fldSimple')
field.set(qn('w:instr'),'PAGE')
foot._p.append(field)
def body(text,size=12):
    p=doc.add_paragraph()
    fmt(p.add_run(text),size)
    return p
def heading(text):
    p=doc.add_heading(level=2)
    p.paragraph_format.space_before=Pt(9)
    p.paragraph_format.space_after=Pt(4)
    fmt(p.add_run(text),16,green,True)
def chapter(label,title):
    p=doc.add_paragraph()
    p.paragraph_format.page_break_before=True
    p.paragraph_format.keep_with_next=True
    fmt(p.add_run(label.upper()),11,rust,True)
    p=doc.add_heading(level=1)
    p.paragraph_format.space_before=Pt(0)
    p.paragraph_format.space_after=Pt(10)
    fmt(p.add_run(title),23,green,True)
def note(text):
    p=doc.add_paragraph()
    p.paragraph_format.space_before=Pt(5)
    fmt(p.add_run(text),10.5,muted)
    return p
def table(widths,rows,numeric=()):
    t=doc.add_table(rows=0,cols=len(widths))
    t.autofit=False
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    for i,row in enumerate(rows):
        r=t.add_row()
        tr=r._tr.get_or_add_trPr()
        tr.append(OxmlElement('w:cantSplit'))
        if not i:tr.append(OxmlElement('w:tblHeader'))
        for j,(c,w,value) in enumerate(zip(r.cells,widths,row)):
            c.width=Inches(w)
            fill=OxmlElement('w:shd')
            fill.set(qn('w:fill'),green if not i else ('EAF3EF' if i%2 else 'F6F8F7'))
            c._tc.get_or_add_tcPr().append(fill)
            p=c.paragraphs[0]
            pf=p.paragraph_format
            pf.space_before=pf.space_after=Pt(5)
            pf.line_spacing=1.04
            if j in numeric:p.alignment=2
            fmt(p.add_run(value),11.5,'FFFFFF' if not i else ink,not i or j==0)
def pair(number,first,second,caption,ht=5.02):
    p=doc.add_paragraph()
    p.alignment=1
    p.paragraph_format.keep_with_next=True
    p.paragraph_format.line_spacing=1.0
    for ix,(name,alt) in enumerate((first,second)):
        if ix:fmt(p.add_run('     '),15)
        pic=p.add_run().add_picture(str(ROOT/'images'/('android-'+name+'.jpg')),height=Inches(ht))
        if number==3:
            crop=OxmlElement('a:srcRect')
            crop.set('t','2040')
            pic._inline.graphic.graphicData.pic.blipFill.insert(1,crop)
            pic.height=int(pic.height*.9796)
        pic._inline.docPr.set('descr',alt)
    c=doc.add_paragraph(style='Caption')
    fmt(c.add_run('Figure '+str(number)+'. '),11,green,True)
    fmt(c.add_run(caption),11,ink)
def diagram(name,desc):
    p=doc.add_paragraph()
    p.alignment=1
    p.paragraph_format.line_spacing=1
    pic=p.add_run().add_picture(str(ROOT/'images'/(name+'.png')),width=Inches(6.4))
    pic._inline.docPr.set('descr',desc)
def link(p,title,url):
    h=OxmlElement('w:hyperlink')
    h.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
    r=fmt(p.add_run(title),11,green,True)
    r.underline=True
    h.append(r._r)
    p._p.append(h)

p=doc.add_paragraph(style='Title')
fmt(p.add_run('Tiffin Lane'),34,green,True)
p=doc.add_paragraph()
fmt(p.add_run('How three apps manage one food delivery'),20,ink,True)
p=doc.add_paragraph()
fmt(p.add_run('Ayushman Ghosh'),15,green,True)
fmt(p.add_run('\nIIIT Pune\nDecember 2026'),12,muted)
heading('Abstract')
body('When a customer places an order, how can the kitchen and rider act on the same information without charging twice or handing over the wrong meal? Tiffin Lane explores this question through three Android apps connected to one local service.')
body('A physical phone test followed a bowl and a salad from checkout to a five-star rating. The kitchen ticket, rider history and customer receipt carried the same order number. In an earlier stock test, 64 buyers competed for 17 portions. The system accepted exactly 17 orders.')
body('The results support the basic order flow under controlled conditions. The project uses fictional accounts, simulated payments and a small street map. It does not establish how a commercial delivery platform operates.')
body('A second question arose when the only available rider was assigned to a meal still cooking. Across 10,000 simulated pairs with bounded forecast errors, a rule that allowed a short trip during the wait saved 5.66 minutes per order on average. A second rider arriving three minutes later reduced that saving to 25 seconds.')
heading('Report guide')
table([1.13,5.32],[('Pages','Topic'),('2','Research method and system design'),('3–6','A complete phone order, with screenshots and test results'),('7–9','Stock, refunds, recommendations, rider assignment and arrival times'),('10–11','Dispatch experiment and its limits'),('12','Conclusions, demonstration guide and sources')])
note('Project version 1.1.0 with the customer tracking update. The companion video, Tiffin Lane – Male Narration, runs for 1 minute 54 seconds.')

chapter('01   Research method','How the three apps stay in sync')
body('The study began with an inspection of a single Zomato Android installation, version 20.1.0. The client contained search filters, menu choices and twelve order status labels. Those observations raised questions about how an order could move between users.')
body('A phone app cannot reveal which databases, ranking formulas or dispatch policies a remote service uses. Tiffin Lane is an independent educational prototype. The design choices below belong to this project.')
heading('One shop, three views')
body('A Windows laptop runs the shop in Docker. Each Android app uses a WebView, a built-in browser that displays one role’s interface. USB connects the phone to the laptop. The same screens also work in a desktop browser.')
diagram('architecture','The customer, kitchen and rider apps send requests to one service backed by PostgreSQL and Redis.')
heading('Where the order is stored')
body('A Python service checks who is signed in and which order they may change. PostgreSQL stores orders, payments and stock. Redis holds a temporary copy of menu data for faster browsing. At checkout the service always checks the database again.')
body('When the kitchen accepts an order, the service records the change and a notice together. The customer app receives the notice and asks for the latest order. If the connection drops, the app can request the current state again.')
heading('How the project was evaluated')
body('A phone walkthrough checked one complete order. Automated browser tests checked tracking and recovery. Simulations compared alternative decisions on the same fictional orders.')
note('Project sources [1] and [2] describe the client observations, permissions and data flow.')

chapter('02   Customer app','From the menu to checkout')
body('Arya selected Square as the delivery destination and opened Bowl House. She chose a regular bowl with the hot spice option, added a cucumber salad and reviewed both items before paying.')
pair(1,('custom-0003','Regular bowl with Hot selected and cucumber salad checked.'),('pay-0000','Checkout with LANE30 applied, free delivery and a total of 265 rupees.'),'The customer selects a meal on the left and checks the final price on the right. The test payment moves no real money.')
heading('How the total was calculated')
body('The bowl cost ₹200 and the salad cost ₹65. The ₹265 food total met the ₹250 minimum for LANE30. The coupon removed the ₹30 delivery charge, so the final total was ₹265.')
body('The service saved a price quote for that version of the cart. At confirmation it checked the customer, price and stock again. Repeating the same confirmation must not create a second order.')
note('Android walkthrough [3]. Figures 1–4 show one phone order recorded on 22 December 2026.')

chapter('03   Kitchen and rider apps','Who can collect the meal?')
body('Bowl House received ticket #CBD5EE34 with the same two dishes and ₹265 food total. The kitchen accepted it, saw an initial preparation estimate of 14 minutes and marked the meal ready. The demonstration shortened the waiting time.')
pair(2,('kitchen-0000','Bowl House receives ticket CBD5EE34 for a hot bowl and cucumber salad.'),('pickup-0000','Rider sees the same ticket, destination Square and the Confirm pickup button.'),'The kitchen ticket and the rider’s collection screen share one order number. The rider also sees the delivery instruction to ring the bell.')
heading('Two conditions for pickup')
body('When Sam went online, the system assigned him the ticket. He recorded his arrival at Bowl House. The app allowed collection because the kitchen had marked the food ready and the assigned rider had arrived.')
body('If a rider releases an order before collection, another rider must record a new arrival. The first rider can no longer collect it. After pickup, the system flags a lost connection instead of giving a second rider the same meal.')
note('Evidence [2–4]. The kitchen’s preparation estimate is a prediction. The video does not measure actual cooking time.')

chapter('04   Customer tracking','What the map tells the customer')
body('The Orders screen now shows the kitchen and destination as soon as the order is placed. The brown marker identifies the kitchen and the red marker shows the drop-off. A green marker represents the rider when a position is available.')
pair(3,('route-0000','Order route with a 10 to 15 minute estimate and a Simulate delivery button.'),('route-0016','Simulated rider approaching the kitchen with about 47 seconds remaining.'),'The route on the left has a 10–15 minute travel estimate. The 47 seconds on the right measure time left in the simulation.',4.63)
heading('A repeatable test at home')
body('Tap Simulate delivery to start a 60-second replay. The rider approaches the kitchen for 24 seconds, waits for 4 seconds, then travels to the destination for 32 seconds. Exit simulation returns to the current order. The replay cannot complete a delivery.')
heading('Live tracking works differently')
body('After pickup, the rider can choose Share GPS and keep the app visible. The customer app checks about every six seconds. Readings expire within 45 seconds. If sharing stops, the rider marker disappears and the planned route stays visible.')
note('Map data © OpenStreetMap contributors, ODbL 1.0 [6]. The small Delhi map has limited coverage. The demo rejects positions beyond 25 km from its origin.')

chapter('05   Test results','What worked on the phone')
body('The three Android apps ran on one RMX3870 handset connected by USB to a Windows laptop. The tester switched between roles. The order reached Delivered, and the customer saved a five-star rating.')
pair(4,('receipt-0004','Rider history lists one completed Bowl House trip and 35 rupees in demo earnings.'),('rating-0006','Customer sees Delivered, 265 rupees paid and a saved five-star rating.'),'Ticket #CBD5EE34 shows ₹35 in rider earnings and ₹265 paid for the meal. Both amounts are simulated.',4.35)
heading('What each test established')
table([1.42,5.03],[('Test','Observed result'),('Android','Checkout, acceptance, pickup, delivery and rating passed. The replay ran on the phone without physical travel.'),('Browser','The automated test verified marker movement, replay exit and the unchanged order. Mock GPS updates changed the road distance. Stopping sharing removed the rider marker.'),('Still open','The phone showed a connection warning while Rider was in the background. Physical GPS accuracy, permission prompts and USB reconnection still need separate tests.')])
note('Evidence [3–4]. Simulated positions cannot establish real GPS accuracy.')

chapter('06   Reliability','Can two buyers get the last portion?')
body('In an earlier release test, 64 buyers tried to purchase the same dish at the same time. The test compared receipts, kitchen tickets and stock to check whether the shop sold more meals than it had.')
table([2.25,1.26,1.36,1.58],[('Starting supply','Accepted','Median time','95th percentile'),('80 portions, cache on','64 of 64','1,278 ms','2,086 ms'),('17 portions, cache off','17 of 64','885.5 ms','1,228 ms')],(1,2,3))
body('Neither run oversold the dish. The median is the middle checkout time. The last column shows the time within which 95% of checkouts finished. The second run changed both stock and caching, so it cannot show whether disabling the cache made checkout faster.')
heading('When does a refund restore stock?')
body('Returning money and returning a meal to the menu are separate decisions. Food already in preparation still uses ingredients. The cancellation test recorded three charges and three refunds, leaving a net balance of zero. Only two portions returned to stock.')
table([3.25,1.55,1.65],[('Event','Refund','Stock restored'),('Customer cancels before cooking','Yes','Yes'),('Kitchen declines the ticket','Yes','Yes'),('Customer cancels during cooking','Yes','No')])
heading('What happens if two actions overlap?')
body('In 12 tests, the rider tried to collect and release the same ticket at nearly the same time. Collection won five times and release won seven times. Each order eventually reached delivery once.')
body('A separate recovery test interrupted acknowledgement of two update notices. After restart, both notices cleared. The shop still had one ticket, one charge and one stock deduction.')
heading('Checks repeated for this report')
body('Five local checks passed. They covered order history and ratings, restaurant ranking, rider assignment, arrival estimates and project files. The file check verified 92 build inputs and the local documentation links.')
note('Earlier controlled results [4]. The load figures come from the version 1.0 benchmark on one machine. They do not measure production capacity.')

chapter('07   Restaurant recommendations','Which restaurants should appear first?')
body('A customer may want a familiar meal one day and a different cuisine the next. The study compared six ways to order restaurant suggestions. The question was whether the customer’s next choice would appear among the first three results.')
heading('How the comparison worked')
body('The experiment created 48 fictional markets with 60 diners each. For each of the 2,880 diners, the test hid one future choice. Every method ranked the same 24 eligible restaurants using only information available before that choice.')
table([1.56,3.61,1.28],[('Method','What it uses','Top three'),('Distance','How close the restaurant is','11.98%'),('Popularity','What other customers ordered','20.83%'),('Repeat orders','Where this diner previously ordered','27.53%'),('Ingredients','Similarity to previous meals','22.36%'),('Shared buyers','Choices by diners with similar histories','17.05%'),('Combined','Repeat orders, ingredients, popularity and shared buyers','30.69%')],(2,))
heading('What the result means')
body('The combined method put the hidden choice in the first three results about 31 times out of 100. It improved on repeat orders by 3.16 percentage points. Resampling the 48 markets gave a 95% interval of 1.91 to 4.41 percentage points for that improvement.')
body('The combined method still missed most next choices. In a separate three-restaurant test, diners deliberately changed preferences. The combined method put the correct choice first only 4.8% of the time, compared with 33.8% for distance.')
heading('Design decision')
body('The app offers For you, Popular and Nearest first. A diner who wants something different can change the order of results instead of relying on past choices.')
note('Benchmark [5]. The main experiment measured the first three suggestions. The smaller preference-change test measured only the first suggestion.')

chapter('08   Rider assignment','How far away is the meal?')
body('The nearest rider may reach the kitchen well before the food is ready. Tiffin Lane compares travel time, remaining preparation time and likely waiting time. It considers available riders and pending pickups together.')
heading('An example of an arrival estimate')
body('Suppose a rider needs 6 minutes to reach a kitchen and the food needs 10 minutes to cook. Both tasks can happen at the same time. Pickup can begin after about 10 minutes, rather than 16. The estimate then adds 90 seconds for collection, plus the travel time to the customer.')
heading('What the experiments showed')
table([2.13,4.32],[('Question','Result and interpretation'),('Did the system find the lowest predicted cost?','Yes, on 500 small test cases. The test compared the chosen assignment with every possible valid assignment.'),('Did joint assignment help?','In the two-rider simulation, average time per order fell from 1,188.1 to 1,167.7 seconds. The saving was 20.4 seconds per order.'),('Did overlapping tasks improve the estimate?','Average absolute error fell from 265.7 to 120.8 seconds. This measures how far estimates were from simulated arrival times, regardless of direction.'),('What if the kitchen forecast is wrong?','With deliberately reversed forecasts, the model took 15.4 seconds longer per order than nearest first. A more cautious rule reduced the gap to 8.8 seconds.')])
heading('Where the estimate can fail')
body('The cautious rule halves the spare time used in matching when an automatic preparation estimate has fewer than three past examples. It leaves the displayed preparation time unchanged.')
body('The arrival range covered 96.87% of 2,043 simulated orders with location data, but its average width was about 10.4 minutes. A wide range can include most arrivals and still be inconvenient for customers.')
note('Benchmark [5]. The first simulator shared assumptions with the routing model. Physical travel times and rider fairness remain unverified.')

chapter('09   Dispatch experiment','Which meal should go first?')
body('Two orders were waiting at Bowl House in an isolated test shop. The kitchen gave the older order, A, a 30-minute preparation estimate. It marked B ready. When one rider went online, the service assigned A. Only when a second rider joined did B get a rider.')
body('The reason lies in how the queue is built. With one free rider, only the oldest eligible ticket reaches the matching algorithm. Even a perfect assignment solver cannot choose a meal it never sees. The test reproduced this decision without timing a real delivery.')
heading('Could the rider deliver B during the wait?')
body('Consider a separate example. A needs 20 more minutes. Travel takes 6 minutes each way for A and 4 for B. The rider starts at the kitchen and becomes available immediately after each handover.')
diagram('dispatch-comparison','In this example delivering B first saves B 34.5 minutes and leaves A unchanged at 28.5 minutes.')
heading('A rule that protects the older order')
body('Allow the trip only if the rider can return before the earliest expected finish for A. Add 25% to each travel leg and allow A to finish 5 minutes early. Here, B needs at most 12½ minutes including pickup and handover. A could be ready in 15 minutes, leaving 2½ minutes to spare.')
note('Source [7]. The guarded policy runs only in the simulation. The deployed prototype still assigns the oldest eligible ticket first.')

chapter('10   Dispatch results','When does the return rule help?')
body('Each trial began with one rider at one kitchen, an older meal cooking and a newer meal packed. The experiment replayed the same 10,000 pairs under three policies. Each comparison held the actual cooking and travel times fixed.')
heading('How much protection does the older order get?')
body('In the main test, preparation errors stayed within 5 minutes and travel errors within 25%. The table compares completion times with the oldest-first policy. Mean savings include both meals in every pair, including pairs where the decision stayed the same.')
table([1.81,1.33,1.52,1.79],[('Policy','B first','A delayed','Mean saving per order'),('Oldest first','0','0','0 min'),('Ready first','10,000','4,674','13.55 min'),('Protected return','2,813','0','5.66 min')],(1,2,3))
body('Always sending B first saved the most time overall, but delayed nearly half of the older orders. The return rule avoided those delays by design while the assumed bounds held. It did not eliminate risk outside those bounds.')
heading('Where the result changes')
table([2.69,1.48,2.28],[('Protected return scenario','A delayed','Mean saving per order'),('Exact forecasts','0','340.14 seconds'),('Errors up to 5 min and 25%','0','339.54 seconds'),('Errors up to 10 min and 50%','131','338.14 seconds'),('Second rider after 3 min, bounded errors','0','25.32 seconds')],(1,2))
body('Under severe errors, 11 older orders lost more than five minutes. A second rider sharply reduced the benefit of changing the queue. The results apply to these selected cases. We do not know how often they occur in commercial operations.')
heading('What would settle the question?')
body('How does Zomato decide whether to reserve the rider or send the ready meal first? Answering this would require authorised dispatch records with candidate orders, rider availability and kitchen timestamps. Customer screens alone cannot reveal the rule.')
note('Source [7]. The simulator assumes symmetric travel and immediate rider availability after delivery. It does not model a citywide fleet.')

chapter('11   Conclusion and sources','What the demonstration establishes')
body('One shared order record let three different users complete a delivery. The kitchen could prepare the correct meal, the rider could collect it only after arrival, and the customer could check the result. The clearest evidence is the same ticket number on all three screens.')
body('The replay makes route tracking easy to demonstrate at home. A useful next test would put the customer and rider on separate phones, record how long a fresh location takes to appear and check that ending consent removes the marker. Repeating the test after a USB interruption would also check recovery.')
heading('How to repeat the demonstration')
for line in ['Start the shared shop on Windows with Docker Desktop and Python. Use the three browser ports on page 2, or connect the installed Android apps by USB.','Use fictional accounts. Order from Bowl House, accept the ticket in Kitchen and mark it ready. Bring a rider online, record arrival and confirm pickup.','Open Orders in Customer. Run the simulation, then exit it. Confirm delivery in Rider and submit a rating in Customer. Compare the order numbers.']:
    p=doc.add_paragraph(style='List Number')
    fmt(p.add_run(line))
heading('Evidence and references')
def source(n,text):
    p=doc.add_paragraph()
    p.paragraph_format.space_after=Pt(5)
    fmt(p.add_run('['+str(n)+']  '),11,green,True)
    fmt(p.add_run(text),11)
    return p
p=source(1,'Ghosh, A. (2026). Tiffin Lane project. See docs/Evidence.md for the limits of the Android observations. ')
link(p,'Project repository','https://github.com/ayushman4107/Reverse-Engineering-Zomato')
source(2,'System design and setup. See docs/Architecture.md, docs/Shared.md and android/Quickstart.md in the project folder.')
source(3,'Android walkthrough, 22 December 2026. Order #CBD5EE34. Figures 1–4 use original phone captures. The companion video uses synthetic English narration and an accelerated map replay.')
source(4,'Test procedures. See docs/Testing.md, tests/browser/handoff.cjs and the load, reconcile, recovery and handoff_race scripts in tests/integration/.')
source(5,'Simulation methods and results. See benchmarks/Study.md and the results, stress and validation JSON files in benchmarks/results/.')
p=source(6,'Delhi map data © ')
link(p,'OpenStreetMap contributors','https://www.openstreetmap.org/copyright')
fmt(p.add_run('. The adapted database uses the '),11)
link(p,'Open Database License 1.0','https://opendatacommons.org/licenses/odbl/1-0/')
fmt(p.add_run('. See apps/customer/map/Attribution.md.'),11)
source(7,'Dispatch study. See benchmarks/Dispatch.md, tests/integration/queue_probe.py and the queue_window and pickup_delay scripts and CSV results in benchmarks/.')
doc.core_properties.title='Tiffin Lane: How three apps manage one food delivery'
doc.core_properties.author='Ayushman Ghosh'
doc.core_properties.subject='IIIT Pune, food delivery systems study'
doc.core_properties.comments=''
doc.save(Path(sys.argv[1]) if len(sys.argv)==2 else ROOT/'Tiffin-Lane.docx')
