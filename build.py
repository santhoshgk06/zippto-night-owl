"""Usage: python build.py <dataset_dir>  -> data/orders.parquet and report.pdf"""
import sys, os, duckdb, numpy as np, pandas as pd
from math import erfc, sqrt
from reportlab.platypus import SimpleDocTemplate, Paragraph as P, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
root=os.path.abspath('.'); os.chdir(sys.argv[1]); con=duckdb.connect()
def q(s): return con.execute(s).df()
for s in duckdb.extract_statements(open(f'{root}/sql/01_clean.sql').read()): con.execute(s.query)
o=q("""select o.order_id,o.customer_id,o.store_id,o.city_clean city,a.experiment_group grp,o.ts_ist,o.gmv,o.discount,o.delivery_fee,o.refund,
 (delivered_minutes<=promised_minutes)::int ontime, post, band, c.rider_cost_per_order rider,
 0.22*(gmv-discount)+delivery_fee-rider_cost_per_order-7 cm_pre
 from orders o join read_csv('cost_rider_by_hour.csv') c on c.hour=hour(ts_ist)
 left join read_csv('experiment_assignment.csv') a using(customer_id)""")
assert o.grp.notna().all() and len(o)==316981
day=o.ts_ist.dt.normalize(); o['week']=(day-pd.Timestamp('2026-08-03')).dt.days//7+1
o['hours']=pd.cut(o.ts_ist.dt.hour,[-1,3,11,17,23],labels=['00-04','04-12','12-18','18-24']).astype(str)
night=o.post&(o.band=='night')
n=night.groupby([o.city,day]).transform('sum')
o['store_cost']=np.where(night,4*2300/n.where(n>0,1),0.0)
assert abs(o.store_cost.sum()-16*56*2300)<1
o['cm']=o.cm_pre-o.store_cost
o['customer']=pd.factorize(o.customer_id)[0]
os.makedirs(f'{root}/data',exist_ok=True)
o[['order_id','customer','store_id','city','grp','ts_ist','week','hours','gmv','refund','ontime','cm']].to_parquet(f'{root}/data/orders.parquet',index=False)
p=o[o.post]; N=p[p.band=='night']
# unit economics
band=p.groupby(['hours','city']).cm.mean().unstack().round(2)
# experiment: every assigned user, zeros included
u=q("select customer_id, experiment_group grp from read_csv('experiment_assignment.csv')").set_index('customer_id')
g=p.groupby('customer_id'); u['orders']=g.size(); u['cm']=g.cm_pre.sum()
u['night']=N.groupby('customer_id').size(); u['day']=p[p.band=='day'].groupby('customer_id').size()
u['ncm']=N.groupby('customer_id').cm_pre.sum(); u=u.fillna(0); u['conv']=(u.night>0)*1.0
u['aov']=N.groupby('customer_id').gmv.mean()
pre=o[~o.post].groupby('customer_id'); u['pre']=pre.size(); u['pre']=u.pre.fillna(0); u['preaov']=pre.gmv.mean()
def test(a,b):
    a,b=a.dropna(),b.dropna(); d=a.mean()-b.mean(); se=sqrt(a.var()/len(a)+b.var()/len(b))
    return [f'{a.mean():.3f}',f'{b.mean():.3f}',f'{d:+.3f}',f'{d-1.96*se:+.3f} to {d+1.96*se:+.3f}',f'{erfc(abs(d/se)/sqrt(2)):.3g}']
F,C=u[u.grp=='free_delivery'],u[u.grp=='control']
exp=[['Metric (per user)','Free','Control','Diff','95% CI','p']]+[[l]+test(F[k],C[k]) for l,k in [
 ('Night conversion','conv'),('Night orders','night'),('Night AOV, Rs','aov'),('All orders','orders'),('Day orders','day'),
 ('Night margin pre-store, Rs','ncm'),('Total margin pre-store, Rs','cm'),('Pre-launch orders (balance)','pre'),('Pre-launch AOV (balance)','preaov')]]
srm=erfc(sqrt((len(F)-len(C))**2/len(u)/2))
wk=[['Week since launch','Night order lift','95% CI']]
for w in range(1,9):
    k=N[N.week==w+8].groupby('customer_id').size()
    a=k.reindex(F.index,fill_value=0); b=k.reindex(C.index,fill_value=0)
    se=sqrt(a.var()/len(a)+b.var()/len(b)); d=a.mean()-b.mean(); base=b.mean()
    wk.append([w,f'{100*d/base:+.1f}%',f'{100*(d-1.96*se)/base:+.1f}% to {100*(d+1.96*se)/base:+.1f}%'])
# scenarios
cost=16*56*2300; loss=N.cm.sum(); pren=N.cm_pre.sum()
fc=N[N.grp=='control']; m=fc.cm_pre.mean(); vol=len(fc)/len(C)*len(u)
allfee=vol*m-cost
be=cost/896/N.cm_pre.mean(); actual=len(N)/896
city=N.groupby('city').agg(orders=('cm','size'),pre=('cm_pre','sum'),cm=('cm','mean'))
city['stores_supported']=city.pre/(56*2300)
# bonus 1: night users' day behaviour, before and after
nu=u.night>0; pd_pre=u.pre/8; pd_post=u.day/8
beh=[['Orders per user per week','Night users','Others'],['Pre-launch (all hours)',f'{pd_pre[nu].mean():.3f}',f'{pd_pre[~nu].mean():.3f}'],['Since launch (day only)',f'{pd_post[nu].mean():.3f}',f'{pd_post[~nu].mean():.3f}']]
# bonus 2: forecast = mean of same weekday over previous 4 weeks
s=N.groupby([N.ts_ist.dt.normalize(),'city']).size().unstack()
def fcst(h,days):
    base=h.tail(28).groupby(h.tail(28).index.dayofweek).mean()
    return pd.DataFrame([base.loc[x.dayofweek] for x in days],index=days)
test_=s.iloc[-14:]; pred=fcst(s.iloc[:-14],test_.index)
mape=float((abs(pred.sum(axis=1)-test_.sum(axis=1))/test_.sum(axis=1)).mean()*100)
f=fcst(s,pd.date_range(s.index[-1]+pd.Timedelta(days=1),periods=28))
fw=f.groupby(np.arange(28)//7).sum().round().astype(int)
# data quality
a=q("""select (select count(*) from raw) raw,(select count(*) from dedup) dd,(select count(*) from raw where created_at like '%Z') utc,
(select count(*) from raw where trim(city)<>city or city not in('Bengaluru','Mumbai','Gurugram','Hyderabad')) city,
(select count(*) from raw where status='REFUNDED') rr,(select count(*) from dedup where status='REFUNDED') rd,
(select count(*) from raw where is_test) tr,(select count(*) from dedup where is_test) td,
(select count(*) from raw where status='CANCELLED') cr,(select count(*) from dedup where status='CANCELLED' and not is_test) cd""").iloc[0]
assert a.dd-a.rd-a.cd-a.td==316981, (a.dd,a.rd,a.cd,a.td)
dq=[['Issue','Raw rows','Fix'],['Duplicates',a.raw-a.dd,'One row per order_id, app copy kept'],['City spellings',a.city,'Mapped to 4 names'],
['UTC timestamps (legacy_pos)',a.utc,'+5:30 to IST'],['Refunds as negative rows',a.rr,f'Linked via -R suffix ({a.rd} unique)'],['Test orders',a.tr,f'Excluded ({a.td} after dedup)'],['Cancelled',a.cr,f'Excluded ({a.cd} after dedup)']]
dq=[[r[0],r[1],'After' if i==0 else 0,r[2]] for i,r in enumerate(dq)]
# margin build-up
w=p.assign(goods=.22*(p.gmv-p.discount),fee=p.delivery_fee,net=p.cm_pre+p.rider+7,pack=7.0)
w=w.groupby('band')[['gmv','discount','goods','fee','net','rider','pack','store_cost','cm']].mean()
names=['GMV','Discount','22% of (GMV - discount)','Delivery fee','Net revenue','Rider cost','Packaging','Night store cost','Contribution margin']
wf=[['Per order, Rs','Night','Day']]+[[n,f'{w.loc["night",c]:.2f}',f'{w.loc["day",c]:.2f}'] for n,c in zip(names,w.columns)]
# 12 questions with queries
import re, textwrap
from reportlab.platypus import Preformatted
parts=re.split(r'^-- (Q.*)$',open(f'{root}/sql/02_questions.sql').read(),flags=re.M)
sql={}
for label,body in zip(parts[1::2],parts[2::2]):
    ns=[int(x) for x in re.findall(r'\d+',label)]
    for n in ns: sql[n]=body.strip() if n==ns[0] else f'Same query as Q{ns[0]}'
ans=[[c.strip() for c in l.strip().strip('|').split('|')] for l in open(f'{root}/ANSWERS.md') if re.match(r'\| \d+ ',l)]
assert len(ans)==12 and len(sql)==12
ans=[[x.replace('(₹)','(Rs)').replace('₹','Rs ').replace('−','-') for x in r] for r in ans]
B=getSampleStyleSheet()['BodyText']; B.fontSize=8.5; B.leading=11
code=getSampleStyleSheet()['Code']; code.fontSize=6; code.leading=7.2; code.leftIndent=0
wrap=lambda t:'\n'.join(x for l in t.split('\n') for x in textwrap.wrap(l,72,subsequent_indent='    '))
from reportlab.platypus import KeepTogether
code.fontName='Courier'; code.fontSize=7.5; code.leading=9.2; code.backColor=colors.HexColor('#f4f4f4'); code.borderPadding=6
QH=getSampleStyleSheet()['Heading4']
qt=[KeepTogether([P(f'Q{n}. {q_}',QH),P(f'<b>Answer:</b> {a_}',B),Spacer(1,9),Preformatted(sql[int(n)],code),Spacer(1,8)]) for n,q_,a_ in ans]
# charts, store economics, sensitivity
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from reportlab.platypus import Image
import io
fig,ax=plt.subplots(1,2,figsize=(7.2,2.5))
cs=city.cm.sort_values(); ax[0].barh(cs.index,cs.values,color='#c0392b'); ax[0].set_title('Night margin per order, Rs',fontsize=9)
x=range(1,9); y=[float(r[1].rstrip('%')) for r in wk[1:]]; ci=[[float(v.rstrip('%')) for v in r[2].split(' to ')] for r in wk[1:]]
ax[1].fill_between(x,[c[0] for c in ci],[c[1] for c in ci],alpha=.25); ax[1].plot(x,y,marker='o'); ax[1].axhline(0,color='grey',lw=.8)
ax[1].set_title('Free-delivery night order lift by week, % (95% CI)',fontsize=9)
for a_ in ax: a_.tick_params(labelsize=8); a_.spines[['top','right']].set_visible(False)
plt.tight_layout(); buf=io.BytesIO(); plt.savefig(buf,format='png',dpi=200); buf.seek(0); chart=Image(buf,width=500,height=174)
sn=N.groupby(['city','store_id']).agg(n=('cm','size'),pre=('cm_pre','sum')).reset_index()
sn['per']=sn.n/56; sn['res']=sn.pre-56*2300
assert len(sn)==16 and abs(sn.res.sum()-loss)<1
stores=[['City','Store','Orders per night','8-week result, Rs']]+[[r.city,r.store_id,f'{r.per:.1f}',f'{r.res:,.0f}'] for r in sn.sort_values('res').itertuples()]
losing=int((sn.res<0).sum())
sens=[['Night margin per order','Rs']]+[[l,f'{v:.2f}'] for l,v in [('Base case (cost sheet)',N.cm.mean()),('Refunds deducted',N.cm.mean()-N.refund.mean()),
 ('Store cost 20% lower',N.cm_pre.mean()-.8*cost/len(N)),('Store cost 20% higher',N.cm_pre.mean()-1.2*cost/len(N)),('Rider cost Rs 10 lower',N.cm.mean()+10)]]
# report
st=getSampleStyleSheet(); B=st['BodyText']; B.fontSize=9.5; B.leading=12.5
H=lambda t:P(t,st['Heading2']); T=lambda t:P(t,B)
def tb(rows):
    t=Table([[P(str(c),st['BodyText']) for c in r] for r in rows],repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')])); return t
day_cm=p[p.band=='day'].cm.mean(); lift=F.night.mean()/C.night.mean()-1
S=[P('CFO memo: Zippto Night Owl',st['Title']),
T(f'<b>Decision: keep nights only as an 8-week fix-or-close trial. Do not expand, and end the blanket free-delivery waiver.</b> Data: 28 Sep to 22 Nov 2026.'),
H('Evidence'),
T(f'<b>1. Nights lose money.</b> Margin per night order is Rs {N.cm.mean():.2f} against Rs {day_cm:.2f} by day; the total night loss was Rs {-loss:,.0f} in 8 weeks. Before store cost a night order earns Rs {N.cm_pre.mean():.2f}, so a store needs {be:.0f} orders a night to break even and averages {actual:.0f}.'),
T(f'<b>2. The waiver buys volume that fades and costs margin.</b> Night orders per user rose {100*lift:.1f}% overall, but weekly lift fell from {wk[1][1]} in week 1 to {wk[8][1]} in week 8. Night margin per assigned user before store cost changed by Rs {F.ncm.mean()-C.ncm.mean():+.2f}.'),
T(f'<b>3. The loss is concentrated.</b> {losing} of 16 night stores do not cover their cost. Margin per night order by city: '+', '.join(f'{i} Rs {r.cm:.2f}' for i,r in city.sort_values("cm").iterrows())+'. Night orders could pay for about '+', '.join(f'{r.stores_supported:.1f} of 4 stores in {i}' for i,r in city.iterrows())+'.'),
chart,
H('Plan and pass mark'),
T(f'Charge the night delivery fee to everyone. Consolidate night stores, starting with Hyderabad and Gurugram. Pass mark after 8 weeks: margin per night order, store cost included, at or above zero in each city. Otherwise close nights there. Charging the fee at control-group demand, with all 16 stores open, gives an estimated 8-week night result of Rs {allfee:,.0f} against Rs {loss:,.0f} actual. That margin would cover about {(allfee+cost)/(56*2300):.0f} of the 16 stores, if demand held after consolidation.'),
H('Risks'),
T('Fewer stores means longer rides: some demand and on-time performance may be lost, and this data cannot size that. Eight weeks is too short to measure long-run habit or retention. The fee estimate extrapolates from the control group, whose behaviour may differ once nobody gets free delivery. Refunds are not deducted, following the cost sheet; deducting them makes the loss larger.'),
PageBreak(),H('M1. Data quality'),T(f'Raw rows {a.raw:,}; after de-duplication {a.dd:,}; clean delivered orders 316,981. Issue counts overlap.'),tb(dq),
H('M2. Unit economics (since launch)'),T('Net revenue = 22% of (GMV - discount) + delivery fee. Margin = net revenue - rider - Rs 7 packaging - night store cost (Rs 2,300 per night store per night). Table: margin per order, Rs.'),
tb([['Hours IST']+list(band.columns)]+[[i]+list(r) for i,r in band.iterrows()]),
Spacer(1,8),tb(wf),Spacer(1,8),tb(sens),H('Night economics by store'),T(f'{losing} of 16 night stores did not cover their night store cost. Result = margin before store cost - 56 nights x Rs 2,300. Closing a store only helps if its orders move to another store, which this data cannot test.'),tb(stores),H('M4. Experiment readout'),T(f'Assigned: free {len(F):,}, control {len(C):,}; sample ratio test p = {srm:.2f}. Pre-launch orders and AOV show no significant difference at 5%. Signup date differs by about 3 days (p = 0.009). Intervals are two-sided normal approximations, unadjusted for multiple tests. AOV covers only users who ordered at night, so it is not a randomised comparison.'),tb(exp),Spacer(1,8),tb(wk),
T('Novelty: the decline in weekly lift is consistent with a novelty effect. Single weeks are noisy, and the experiment should keep running to confirm the lift has gone.'),
H('Bonus: do night users order more in the day?'),tb(beh),T('This compares self-selected groups, so it is not causal. The randomised comparison of day orders (M4 table) is the better test of a spillover habit.'),
H('Bonus: 4-week night order forecast'),T(f'Mean of the same weekday over the previous 4 weeks. Backtest on the last 14 days: mean absolute daily error {mape:.1f}% of total night orders. The forecast is flat week to week by design. No holiday or year-end effects are modelled.'),
tb([['Week from']+list(fw.columns)]+[[(s.index[-1]+pd.Timedelta(days=1+7*i)).strftime('%d %b')]+list(r) for i,r in enumerate(fw.values)]),
H('M7. AI judgment'),T('An AI assistant (Claude) wrote the cleaning SQL, analysis, dashboard and draft of this report. Checks built into the code: the clean order count reconciles from the raw count; allocated store cost sums to the cost-sheet total. Checks run during analysis: duplicate copies agree on GMV and IST time; every refund links to a delivered order. I recomputed the UTC row count, duplicate count, delivered orders, night share, night AOV and night margin in pandas in Google Colab, and all six matched. <b>Where it was wrong:</b> its first contribution-margin query referenced a column alias alongside a subquery, which DuckDB rejects; the query failed and was rewritten.')]
S+=[PageBreak(),H('M3. The 12 questions'),T('Queries run on the cleaned orders table built by sql/01_clean.sql.'),*qt]
SimpleDocTemplate(f'{root}/report.pdf',leftMargin=45,rightMargin=45,topMargin=35,bottomMargin=35).build(S)
print(stores,sens,losing);print(N.cm.mean(),day_cm,allfee,loss,be,mape,srm); print(city,band,sep='\n'); [print(r) for r in exp+wk+beh]; print(fw)
