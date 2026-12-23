"""Power BI project with a portable import model and native PBIR visuals."""
import base64
import json
from textwrap import wrap
from uuid import uuid5, NAMESPACE_URL

SCHEMA = 'https://developer.microsoft.com/json-schemas/fabric/'
INK, PURPLE, TEAL, MUTE = '#17213C', '#5847DD', '#088571', '#53617B'
PCT, INT = '0.0%', '#,0'
DAX = {
    'Customers': ('COUNTROWS(Scores)', INT),
    'Churners': ('SUM(Scores[Churn])', INT),
    'Churn rate': ('DIVIDE([Churners], [Customers])', PCT),
    'Mean risk': ('AVERAGE(Scores[Risk])', PCT),
    'Contact limit': ('SELECTEDVALUE(Capacity[Contacts], 100)', INT),
    'Shortlisted': ('VAR k = [Contact limit] RETURN COALESCE(CALCULATE([Customers], KEEPFILTERS(Scores[Priority] <= k)), 0)', INT),
    'Found': ('VAR k = [Contact limit] RETURN COALESCE(CALCULATE([Churners], KEEPFILTERS(Scores[Priority] <= k)), 0)', INT),
    'Missed': ('[Churners] - [Found]', INT),
    'Precision': ('DIVIDE([Found], [Shortlisted])', PCT),
    'Recall': ('DIVIDE([Found], [Churners])', PCT),
    'Lift': ('DIVIDE([Precision], [Churn rate])', '0.00"×"'),
    'Ranked share': ('MAX(Scores[Cumulative])', PCT),
    'Random baseline': ('MAX(Scores[RandomShare])', PCT),
    'Score': ('MAX(Scores[Risk])', '0.00%'),
    'Months': ('MAX(Scores[Tenure])', INT),
}


def save(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(doc, indent=2, ensure_ascii=False)+'\n').encode())


def identity(label):
    return str(uuid5(NAMESPACE_URL, 'switchboard/bi/'+label))


def schema(name, v='1.0.0'):
    return {'$schema': SCHEMA+'item/report/definition/'+name+'/'+v+'/schema.json'}


def model_file(data, types, size):
    # Base64 keeps arbitrary CSV punctuation out of the Power Query program.
    # Small chunks are used for compatibility with desktop text literal limits.
    parts = wrap(base64.b64encode(data).decode('ascii'), 8000)
    conversions = {'int64':'Int64.Type','string':'type text','double':'type number'}
    mtypes = ', '.join('{"'+k+'", '+conversions[v]+'}' for k,v in types.items())
    expr = ['let', '    Encoded = Text.Combine({'+', '.join('"'+s+'"' for s in parts)+'}),',
            '    Raw = Binary.FromText(Encoded, BinaryEncoding.Base64),',
            '    Source = Csv.Document(Raw, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            '    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),',
            '    Typed = Table.TransformColumnTypes(Headers, {'+mtypes+'}, "en-US")',
            'in', '    Typed']
    limits = [k for k in [25,50,75,100,125,150,200,250,300,400,500] if k<size]+[size]
    capacity = ['let','    Source = #table(type table [Contacts = Int64.Type], {'+
                ', '.join('{'+str(k)+'}' for k in limits)+'})','in','    Source']

    def table(name, fields, expression):
        cols=[]
        for col, dtype in fields.items():
            c = {'name':col, 'dataType':dtype, 'sourceColumn':col,
                 'lineageTag':identity(name+'.'+col),'summarizeBy':'none'}
            if dtype=='int64':
                c['formatString']='0'
            elif dtype=='double':
                c['formatString']='0.00%'
            if col=='Band':
                c['sortByColumn']='BandOrder'
            if col in ['RandomShare','Cumulative','BandOrder','Churn','Accounts']:
                c['isHidden']=True
            cols.append(c)
        return {'name':name,'lineageTag':identity(name),'columns':cols,
                'partitions':[{'name':name,'mode':'import','source':{'type':'m','expression':expression}}]}
    scores = table('Scores',types,expr)
    scores['measures']=[{'name':k,'expression':d,'formatString':fmt,'lineageTag':identity('dax.'+k)}
                        for k,(d,fmt) in DAX.items()]
    return {'name':'Switchboard','compatibilityLevel':1600,
            'model':{'culture':'en-US','defaultPowerBIDataSourceVersion':'powerBI_V3',
                     'sourceQueryCulture':'en-US',
                     'tables':[scores,table('Capacity',{'Contacts':'int64'},capacity)],
                     'annotations':[{'name':'PBI_QueryOrder','value':'["Scores","Capacity"]'}]}}


def lit(v):
    if isinstance(v,bool):
        text=str(v).lower()
    elif isinstance(v,str):
        text="'"+v.replace("'","''")+"'"
    else:
        text=str(v)+'D'
    return {'expr':{'Literal':{'Value':text}}}


def color(v):
    return {'solid':{'color':lit(v)}}


def props(**values):
    return [{'properties':{k:(v if isinstance(v,dict) else lit(v)) for k,v in values.items()}}]


def default(**values):
    result=props(**values)
    result[0]['selector']={'id':'default'}
    return result


def projection(name):
    src='Capacity' if name=='Contacts' else 'Scores'
    kind='Measure' if name in DAX else 'Column'
    return {'field':{kind:{'Expression':{'SourceRef':{'Entity':src}},'Property':name}},
            'queryRef':src+'.'+name,'nativeQueryRef':name}


class Page:
    def __init__(self,folder,label):
        self.key=identity(label).replace('-','')[:20]
        self.path=folder/self.key
        self.doc={**schema('page','2.0.0'),'name':self.key,'displayName':label,'width':1280,
                  'height':800,'displayOption':'FitToPage',
                  'objects':{'background':props(color=color('#F4F6FB'),transparency=0)}}
        self.items=[]

    def visual(self,kind,pos,title='',sort=None,objects=None,**roles):
        i=len(self.items)+1
        key=identity(self.key+str(i)).replace('-','')[:20]
        x,y,w,h=pos
        text=kind=='textbox'
        container={'background':props(show=not text,color=color('#FFFFFF'),transparency=0),
                   'border':props(show=not text,color=color('#E0E4EE'),radius=12),
                   'padding':props(top=8,bottom=8,left=12,right=12)}
        if title:
            container['title']=props(show=True,text=title,fontSize=13,bold=True,fontColor=color(INK))
        v={'visualType':kind,'visualContainerObjects':container}
        if roles:
            state={}
            for role,fields in roles.items():
                arr=[projection(c) for c in fields]
                if role=='Category':
                    arr[0]['active']=True
                state[role]={'projections':arr}
            v['query']={'queryState':state}
            if sort:
                v['query']['sortDefinition']={'sort':[{'field':projection(sort[0])['field'],'direction':sort[1]}]}
        if objects:
            v['objects']=objects
        self.items.append((key,kind))
        save(self.path/'visuals'/key/'visual.json',{**schema('visualContainer','2.1.0'),
             'name':key,'position':dict(x=x,y=y,z=i*1000,tabOrder=i*1000,width=w,height=h),'visual':v})

    def text(self,pos,*lines):
        pp=[{'textRuns':[{'value':s,'textStyle':{'fontFamily':'Segoe UI Semibold' if sz>15 else 'Segoe UI',
             'fontSize':str(sz)+'px','color':tone}}],'horizontalTextAlignment':'left'} for s,sz,tone in lines]
        self.visual('textbox',pos,objects={'general':[{'properties':{'paragraphs':pp}}]})

    def cards(self,fields):
        self.visual('cardVisual',(24,108,1232,108),Data=fields,objects={
            'value':default(fontSize=23,fontColor=color(PURPLE)),
            'label':default(fontSize=11),
            'padding':default(paddingUniform=6),'layout':default(paddingUniform=0)})

    def slicer(self,pos,field,label):
        self.visual('slicer',pos,Values=[field],objects={'data':props(mode='Dropdown'),
            'header':props(show=True,text=label),'selection':props(selectAllCheckboxEnabled=False)})

    def table(self,pos,title,fields,sort):
        self.visual('tableEx',pos,title,Values=fields,sort=sort,
                    objects={'grid':props(rowPadding=5),'columnHeaders':props(fontSize=11,bold=True),
                             'values':props(fontSize=11),'total':props(totals=False)})

    def finish(self,fixed=False):
        if fixed:
            self.doc['visualInteractions']=[{'source':s,'target':t,'type':'NoFilter'}
                for s,k in self.items if k in ('tableEx','lineChart','clusteredBarChart')
                for t,v in self.items if t!=s and v!='textbox']
        save(self.path/'page.json',self.doc)

def make_powerbi(root,data,types,size):
    report=root/'Switchboard.Report'
    folder=report/'definition'
    semantic=root/'Switchboard.SemanticModel'
    save(root/'Switchboard.pbip',{'$schema':SCHEMA+'pbip/pbipProperties/1.0.0/schema.json',
         'version':'1.0','artifacts':[{'report':{'path':report.name}}],'settings':{'enableAutoRecovery':True}})
    save(report/'definition.pbir',{'$schema':SCHEMA+'item/report/definitionProperties/2.0.0/schema.json',
         'version':'4.0','datasetReference':{'byPath':{'path':'../'+semantic.name}}})
    save(semantic/'definition.pbism',{'$schema':SCHEMA+'item/semanticModel/definitionProperties/1.0.0/schema.json',
         'version':'1.0','settings':{'qnaEnabled':False}})
    save(semantic/'model.bim',model_file(data,types,size))
    save(folder/'version.json',{**schema('versionMetadata'),'version':'2.0.0'})
    theme='Switchboard.json'
    save(report/'StaticResources'/'RegisteredResources'/theme,
        {'name':'Switchboard','dataColors':[PURPLE,TEAL,'#EF765D','#5285D7','#D59926','#9172CC','#009DB7','#637198'],
         'background':'#FFFFFF','foreground':INK,'tableAccent':PURPLE,
         'good':TEAL,'neutral':'#DC961A','bad':'#CE4F49'})
    save(folder/'report.json',{**schema('report','3.0.0'),
         'themeCollection':{'customTheme':{'name':theme,'type':'RegisteredResources',
                'reportVersionAtImport':{'visual':'2.1.0','page':'2.0.0','report':'3.0.0'}}},
         'resourcePackages':[{'name':'RegisteredResources','type':'RegisteredResources',
                'items':[{'name':theme,'path':theme,'type':'CustomTheme'}]}]})
    a=Page(folder/'pages','Outreach planner')
    a.text((22,12,945,86),('Switchboard   /   Outreach planner',27,INK),
           ('Ranked by three-month churn risk. Choose one contact limit. A cleared or multiple selection uses 100.',15,MUTE))
    a.slicer((985,14,271,80),'Contacts','Contact limit')
    a.cards(['Shortlisted','Found','Precision','Recall','Lift'])
    a.visual('lineChart',(24,232,730,286),'Churners reached as the list grows',
             Category=['Priority'],Y=['Ranked share','Random baseline'],sort=('Priority','Ascending'),
             objects={'legend':props(show=True,position='Top'),'categoryAxis':props(axisType='Scalar',showAxisTitle=True),
                      'valueAxis':props(start=0,end=1,showAxisTitle=False)})
    a.visual('clusteredBarChart',(770,232,486,286),'Churners found and missed by band',
             Category=['Band'],Y=['Found','Missed'],sort=('Band','Ascending'),
             objects={'legend':props(show=True,position='Top'),'labels':props(show=True)})
    a.table((24,534,1232,210),'Results at this limit by customer group',
            ['Plan','Complaint','Customers','Churners','Shortlisted','Found','Missed','Precision','Recall'],
            ('Customers','Descending'))
    a.text((18,749,1244,46),('UCI Iranian Churn   /   CC BY 4.0    •    Found means a shortlisted customer churned. The curve covers the full test set. No retention effect was measured.',14,MUTE))
    a.finish(fixed=True)
    b=Page(folder/'pages','Customer review')
    b.text((22,12,585,86),('Switchboard   /   Customer review',26,INK),
           ('Compare predicted risk with month 12 outcomes.',15,MUTE))
    b.slicer((616,14,220,80),'Plan','Tariff plan')
    b.slicer((850,14,193,80),'Band','Risk band')
    b.slicer((1057,14,199,80),'Complaint','Complaint')
    b.cards(['Customers','Churners','Mean risk','Churn rate'])
    b.visual('clusteredColumnChart',(24,232,652,260),'Estimated and observed churn by risk band',
             Category=['Band'],Y=['Mean risk','Churn rate'],sort=('Band','Ascending'),
             objects={'legend':props(show=True,position='Top'),'labels':props(show=True),
                      'valueAxis':props(start=0,end=1,showAxisTitle=False)})
    b.visual('clusteredBarChart',(692,232,564,260),'Customer count by outcome',
             Category=['Outcome'],Y=['Customers'],sort=('Customers','Descending'),
             objects={'labels':props(show=True)})
    b.table((24,508,1232,236),'Review individual predictions',
            ['Priority','Customer','Plan','Months','Complaint','Band','Score','Outcome'],('Priority','Ascending'))
    b.text((18,749,1244,46),('Low risk below 20%    /    Medium from 20% to below 50%    /    High from 50%    •    Priority is the original rank across all test customers.',14,MUTE))
    b.finish()
    save(folder/'pages'/'pages.json',{**schema('pagesMetadata'),'pageOrder':[a.key,b.key],'activePageName':a.key})
