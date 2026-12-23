"""Write a packaged Tableau workbook with a relative text-file connection."""
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL
from copy import deepcopy
import xml.etree.ElementTree as ET
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

VERSION = '18.1'
DS = 'federated.'+uuid5(NAMESPACE_URL,'switchboard.scores').hex[:28]
CONNECTION = 'textscan.'+uuid5(NAMESPACE_URL,'switchboard.source').hex[:28]
P = '[Parameters].[Parameter 1]'
PURPLE, TEAL, NAVY, RED = '#5949E3','#078974','#1A2343','#DB614F'


def tag(parent, tag_name, **attrs):
    return ET.SubElement(parent, tag_name, {k.rstrip('_').replace('_','-'):str(v) for k,v in attrs.items()})


def sid(obj,key):
    tag(obj,'simple-id',uuid='{'+str(uuid5(NAMESPACE_URL,'switchboard.tableau.'+key)).upper()+'}')


def formats(style, attrs):
    for key,val in attrs.items():
        tag(style,'format',attr=key,value=val)


def make_tableau(folder, data, types, n):
    book=ET.Element('workbook',{'original-version':VERSION,'version':VERSION,
                               'xmlns:user':'http://www.tableausoftware.com/xml/user'})
    manifest=tag(book,'document-format-change-manifest')
    tag(manifest,'WindowsPersistSimpleIdentifiers')
    dss=tag(book,'datasources')
    params=tag(dss,'datasource',hasconnection='false',inline='true',name='Parameters',version=VERSION)
    tag(params,'aliases',enabled='yes')
    limit=tag(params,'column',caption='Contact limit',datatype='integer',name='[Parameter 1]',
              param_domain_type='range',role='measure',type='quantitative',value=100)
    tag(limit,'calculation',class_='tableau',formula='100')
    tag(limit,'range',min=1,max=n,step=1)
    src=tag(dss,'datasource',caption='Customer scores',inline='true',name=DS,version=VERSION)
    conn=tag(src,'connection',class_='federated')
    link=tag(tag(conn,'named-connections'),'named-connection',caption='Scores',name=CONNECTION)
    tag(link,'connection',class_='textscan',directory='Data',filename='Scores.csv',server='',password='')
    relation=tag(conn,'relation',connection=CONNECTION,name='Scores.csv',table='[Scores#csv]',type='table')
    cols=tag(relation,'columns',character_set='UTF-8',header='yes',locale='en_US',separator=',')
    records=tag(conn,'metadata-records')
    tag(src,'aliases',enabled='yes')
    definitions={}

    def define(key,typ,formula=None,fmt=None,caption=None):
        attrs={'datatype':typ,'name':'['+key+']','role':'dimension' if typ in ['string','boolean'] else 'measure',
               'type':'nominal' if typ in ['string','boolean'] else 'quantitative'}
        if fmt: attrs['default-format']=fmt
        if caption: attrs['caption']=caption
        obj=tag(src,'column',**attrs)
        if formula: tag(obj,'calculation',class_='tableau',formula=formula)
        definitions[key]=obj

    for i,(key,t) in enumerate(types.items()):
        typ,num={'string':('string',129),'double':('real',5),'int64':('integer',20)}[t]
        tag(cols,'column',datatype=typ,name=key,ordinal=i)
        rec=tag(records,'metadata-record',class_='column')
        for k,v in [('remote-name',key),('remote-type',num),('local-name','['+key+']'),
                    ('parent-name','[Scores.csv]'),('remote-alias',key),('ordinal',i),('local-type',typ),
                    ('aggregation','Count' if typ=='string' else 'Sum'),('contains-null','false')]:
            tag(rec,k).text=str(v)
        define(key,typ,fmt='p0.0%' if typ=='real' else None)
    define('Selected','boolean','[Priority] <= '+P)
    define('Listed','integer','IF [Selected] THEN 1 ELSE 0 END')
    define('Found','integer','IF [Selected] THEN [Churn] ELSE 0 END')
    define('Precision','real','SUM([Found]) / SUM([Listed])','p0.0%')
    define('Recall','real','SUM([Found]) / SUM([Churn])','p0.0%')
    define('Lift','real','[Precision] / (SUM([Churn]) / SUM([Accounts]))','n0.00')
    define('Observed','real','SUM([Churn]) / SUM([Accounts])','p0.0%',caption='Observed churn')
    define('RankLabel','string','RIGHT("0000" + STR([Priority]), 4)',caption='Rank')
    define('RiskGroup','string','IF [Band] = "High" THEN "1  High" ELSEIF [Band] = "Medium" THEN "2  Medium" ELSE "3  Low" END',caption='Risk band')
    tag(src,'layout',dim_ordering='alphabetic',measure_ordering='alphabetic',show_structure='true')
    sheets=tag(book,'worksheets')
    registry={}
    def sources(parent,hasparam):
        refs=tag(parent,'datasources')
        if hasparam: tag(refs,'datasource',name='Parameters')
        tag(refs,'datasource',caption='Customer scores',name=DS)
        if hasparam:
            tag(parent,'datasource-dependencies',datasource='Parameters').append(deepcopy(limit))

    def inst(key,agg):
        return '['+{'None':'none','Avg':'avg','Sum':'sum','User':'usr'}[agg]+':'+key+(':nk]' if agg=='None' else ':qk]')

    def field(key,agg='None'):
        return '['+DS+'].'+inst(key,agg)

    def sheet(name,measure,agg='Sum',dims=(),kind='kpi',tone=PURPLE,planner=True):
        ws=tag(sheets,'worksheet',name=name)
        title=tag(tag(ws,'layout-options'),'title')
        tag(tag(title,'formatted-text'),'run',bold='true',fontsize='12',fontcolor=NAVY).text=name
        table=tag(ws,'table')
        view=tag(table,'view')
        sources(view,planner)
        deps=tag(view,'datasource-dependencies',datasource=DS)
        required=list(dims)+[measure]
        if planner:required.extend(['Priority','Selected','Churn','Accounts','Found','Listed','Precision'])
        if 'Observed' in required:required+=['Churn','Accounts']
        if 'RiskGroup' in required:required.append('Band')
        for col in dict.fromkeys(required):
            deps.append(deepcopy(definitions[col]))
        for col,a in [(k,'None') for k in dims]+[(measure,agg)]+([('Selected','None')] if kind=='table' else []):
            tag(deps,'column-instance',column='['+col+']',derivation=a,name=inst(col,a),pivot='key',
                type='nominal' if a=='None' else 'quantitative')
        if kind=='table':
            filt=tag(view,'filter',class_='categorical',column=field('Selected'))
            tag(filt,'groupfilter',function='member',level=inst('Selected','None'),member='true')
            tag(tag(view,'slices'),'column').text=field('Selected')
        tag(view,'aggregation',value='true')
        style=tag(table,'style')
        if kind=='bar':
            formats(tag(style,'style-rule',element='worksheet'),{'display-field-labels':'false'})
        pane=tag(tag(table,'panes'),'pane',selection_relaxation_option='selection-relaxation-allow')
        tag(tag(pane,'view'),'breakdown',value='auto')
        tag(pane,'mark',class_='Bar' if kind=='bar' else 'Text')
        value=field(measure,agg)
        tag(tag(pane,'encodings'),'text',column=value)
        sty=tag(pane,'style')
        formats(tag(sty,'style-rule',element='mark'),{'mark-color':tone,'mark-labels-show':'true',
                'mark-labels-cull':'true','font-size':24 if kind=='kpi' else 11})
        if kind=='kpi':
            formats(tag(sty,'style-rule',element='cell'),{'font-size':25,'font-weight':'bold',
                        'text-align':'center','vertical-align':'center','color':tone})
        rows=tag(table,'rows')
        if dims:
            rows.text=field(dims[0]) if len(dims)==1 else '('+' / '.join(field(k) for k in dims)+')'
        col=tag(table,'cols')
        if kind=='bar':col.text=value
        sid(ws,'sheet.'+name)
        registry[name]=(kind,planner)
        return name

    k1=[sheet('Shortlisted','Listed'),sheet('Churners found','Found',tone=TEAL),
        sheet('Precision','Precision','User'),sheet('Recall','Recall','User',tone=TEAL),
        sheet('Lift vs random','Lift','User')]
    band=sheet('Churners found by risk band','Found',dims=['RiskGroup'],kind='bar')
    mix=sheet('Shortlisted customers by outcome','Listed',dims=['Outcome'],kind='bar',tone=TEAL)
    detail=sheet('Priority list   /   Estimated churn risk','Risk','Avg',
                 dims=['RankLabel','Customer','Plan','Complaint','Band','Outcome'],kind='table')
    k2=[sheet('Customers','Accounts',planner=False),sheet('Actual churners','Churn',tone=RED,planner=False),
        sheet('Mean risk','Risk','Avg',planner=False),sheet('Churn rate','Observed','User',tone=TEAL,planner=False)]
    reviews=[sheet(title,m,a,dims=[dim],kind='bar',tone=c,planner=False)
             for title,m,a,dim,c in [
             ('Predicted churn by risk band','Risk','Avg','RiskGroup',PURPLE),
             ('Observed churn by risk band','Observed','User','RiskGroup',TEAL),
             ('Observed churn by complaint history','Observed','User','Complaint',RED),
             ('Customer count by plan','Accounts','Sum','Plan',PURPLE)]]
    dashboards=tag(book,'dashboards')
    windows=tag(book,'windows',saved_dpi_scale_factor='1.0',source_height='32')

    def dashboard(name,planner,kpis):
        dash=tag(dashboards,'dashboard',name=name)
        tag(dash,'style')
        tag(dash,'size',maxheight=810,minheight=810,maxwidth=1240,minwidth=1240,sizing_mode='fixed')
        if planner:sources(dash,True)
        base=tag(tag(dash,'zones'),'zone',id=1,type='layout-basic',x=0,y=0,w=100000,h=100000)
        ids=[]
        win=tag(windows,'window',class_='dashboard',name=name,**({'maximized':'true'} if planner else {}))
        views=tag(win,'viewpoints')

        def zone(x,y,w,h,ws='',txt='',control=False,small=False):
            opts={}
            if ws:opts['name']=ws
            if control:opts.update(type='paramctrl',mode='slider',param=P)
            if txt:opts.update(type='text',forceUpdate='true')
            i=len(base)+2
            obj=tag(base,'zone',id=i,x=x,y=y,w=w,h=h,**opts)
            if txt:
                tag(tag(obj,'formatted-text'),'run',fontsize=10 if small else 17,
                    bold='false' if small else 'true',fontcolor='#52627C' if small else NAVY).text=txt
            if ws:
                ids.append(i)
                tag(tag(views,'viewpoint',name=ws),'zoom',type='fit-width' if registry[ws][0]=='table' else 'entire-view')
            formats(tag(obj,'zone-style'),{'border-color':'#E0E4F2','border-style':'none' if txt else 'solid',
                    'border-width':0 if txt else 1,'background-color':'#F4F6FB' if txt else '#FFFFFF','margin':6})

        zone(900,700,68100,5900,txt='Switchboard   /   '+name)
        zone(900,6600,68100,4600,txt=('Change the contact limit to update the shortlist and compare results.' if planner else
            'Full test cohort. The contact limit on the other dashboard does not affect these results.'),small=True)
        if planner:zone(69800,900,29300,10000,control=True)
        width=98000//len(kpis)
        for j,s in enumerate(kpis):
            zone(1000+j*width,11600,width,14000,ws=s)
        if planner:
            zone(1000,26300,49000,28500,ws=band)
            zone(50000,26300,49000,28500,ws=mix)
            zone(1000,55400,98000,37600,ws=detail)
        else:
            for j,s in enumerate(reviews):
                zone(1000+49000*(j%2),26300+33500*(j//2),49000,32900,ws=s)
        zone(1000,93700,98000,5600,txt='UCI Iranian Churn (2020)   /   CC BY 4.0   /   doi.org/10.24432/C5JW3Z     •     Historical scores and outcomes. Outreach effects were not measured.',small=True)
        formats(tag(base,'zone-style'),{'background-color':'#F4F6FB','margin':6})
        sid(dash,'dashboard.'+name)
        tag(win,'active',id=ids[0])
        sid(win,'window.'+name)

    dashboard('Outreach planner',True,k1)
    dashboard('Model check',False,k2)
    for name,(kind,planner) in registry.items():
        win=tag(windows,'window',class_='worksheet',name=name)
        cards=tag(win,'cards')
        left=tag(tag(cards,'edge',name='left'),'strip',size=160)
        for k in ['pages','filters','marks']:tag(left,'card',type=k)
        edge=tag(cards,'edge',name='top')
        for k in ['columns','rows','title']:
            tag(tag(edge,'strip',size=2147483647),'card',type=k)
        if planner:
            right=tag(tag(cards,'edge',name='right'),'strip',size=200)
            tag(right,'card',type='parameter',mode='slider',param=P)
        vp=tag(win,'viewpoint')
        tag(vp,'zoom',type='fit-width' if kind=='table' else 'entire-view')
        sid(win,'window.'+name)

    ET.indent(book,space='  ')
    xml=ET.tostring(book,xml_declaration=True,encoding='utf-8')
    folder.mkdir(parents=True, exist_ok=True)
    with ZipFile(folder/'Switchboard.twbx','w') as z:
        for name,b in [('Switchboard.twb',xml),('Data/Scores.csv',data)]:
            z.writestr(ZipInfo(name),b,compress_type=ZIP_DEFLATED)
