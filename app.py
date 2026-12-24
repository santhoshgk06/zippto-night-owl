import streamlit as st, pandas as pd, altair as alt
st.set_page_config('Zippto Night Owl',page_icon='🌙',layout='wide')
@st.cache_data
def load():
    d=pd.read_parquet('data/orders.parquet')
    d['band']=d.hours.eq('00-04').map({True:'Night',False:'Day'}); return d
d=load()
st.title('🌙 Zippto Night Owl'); st.caption('Are late-night orders making or losing money? Delivered orders, IST, 3 Aug to 22 Nov 2026.')
f=d
for col,label in [('city','City'),('hours','Hour band (IST)'),('grp','Experiment group')]:
    v=st.sidebar.multiselect(label,sorted(d[col].unique()))
    if v: f=f[f[col].isin(v)]
a,b=st.sidebar.slider('Week (9 = night launch)',1,16,(9,16)); f=f[f.week.between(a,b)]
if f.empty: st.info('No orders match these filters.'); st.stop()
for c,(n,v) in zip(st.columns(6),[('Orders',f'{len(f):,}'),('GMV',f'₹{f.gmv.sum()/1e7:.2f} cr'),('AOV',f'₹{f.gmv.mean():.2f}'),('Margin / order',f'₹{f.cm.mean():.2f}'),
 ('Repeat rate',f'{100*(f.customer.value_counts()>=2).mean():.2f}%'),('On-time',f'{100*f.ontime.mean():.2f}%')]): c.metric(n,v,border=True)
st.caption('Repeat rate: customers with 2+ orders in the selection. Margin includes night store cost; refunds are not deducted.')
def summary(cols):
    g=f.groupby(cols)
    t=g.agg(orders=('gmv','size'),gmv=('gmv','sum'),aov=('gmv','mean'),margin=('cm','mean'),on_time=('ontime','mean'))
    c=f.groupby(cols+['customer']).size()
    t['repeat']=100*(c>=2).groupby(level=list(range(len(cols)))).mean(); t['on_time']*=100
    return t.round(2).reset_index()
def bar(t,x,y,title,color=None):
    enc=dict(x=alt.X(x,title=None),y=alt.Y(y,title=None),tooltip=list(t.columns))
    if color: enc.update(color=color,xOffset=color)
    st.subheader(title); st.altair_chart(alt.Chart(t).mark_bar().encode(**enc),width='stretch')
t1,t2,t3,t4=st.tabs(['Trends','Unit economics','Experiment','Drill-down'])
with t1:
    w=summary(['week'])
    cols=st.columns(3)+st.columns(3)
    for c,(k,n) in zip(cols,[('orders','Orders'),('gmv','GMV (₹)'),('aov','AOV (₹)'),('margin','Margin / order (₹)'),('repeat','Repeat rate (%)'),('on_time','On-time (%)')]):
        with c: st.subheader(n); st.line_chart(w,x='week',y=k)
with t2:
    l,r=st.columns(2)
    with l: bar(summary(['city','band']),'city:N','margin:Q','Margin per order by city (₹)','band:N')
    with r: bar(summary(['hours']),'hours:N','margin:Q','Margin per order by hour band (₹)')
    st.dataframe(summary(['city','hours']),width='stretch',hide_index=True)
with t3:
    st.caption('Night orders per assigned user (free 21,098; control 20,902). Uses the city and week filters only. Confidence intervals are in the report.')
    e=d[(d.band=='Night')&d.week.between(a,b)&d.city.isin(f.city.unique())]
    g=e.groupby(['week','grp']).size().rename('per_user').reset_index()
    g['per_user']/=g.grp.map({'free_delivery':21098,'control':20902})
    if g.empty: st.info('Night delivery starts in week 9.')
    else: st.line_chart(g,x='week',y='per_user',color='grp')
with t4:
    city=st.selectbox('City',['All']+sorted(f.city.unique()))
    if city=='All': st.dataframe(summary(['city']),width='stretch',hide_index=True)
    else:
        f=f[f.city==city]; st.dataframe(summary(['store_id']),width='stretch',hide_index=True)
        s=st.selectbox('Store',sorted(f.store_id.unique()))
        st.dataframe(f[f.store_id==s].sort_values('ts_ist',ascending=False).head(500)[['order_id','ts_ist','grp','gmv','refund','ontime','cm']],width='stretch',hide_index=True)
