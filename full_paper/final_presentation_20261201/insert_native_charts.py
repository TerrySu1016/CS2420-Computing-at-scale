"""Insert editable DrawingML charts with complete embedded XLSX data."""
import io,json,zipfile
from pathlib import Path
from xml.etree import ElementTree as E

DEST=Path(__file__).resolve().parent
ROOT=DEST.parent
BUILD=ROOT/'tmp/pdfs/final_slides_20261201/native'
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p':'http://schemas.openxmlformats.org/presentationml/2006/main',
    'c':'http://schemas.openxmlformats.org/drawingml/2006/chart',
    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'pr':'http://schemas.openxmlformats.org/package/2006/relationships',
    'ct':'http://schemas.openxmlformats.org/package/2006/content-types',
    's':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
for k in ('a','p','c','r'):E.register_namespace(k,NS[k])
E.register_namespace('',NS['ct'])


def el(tag,**attrs):
    ns,name=tag.split(':');return E.Element('{'+NS[ns]+'}'+name,{k:str(v) for k,v in attrs.items()})


def sub(parent,tag,**attrs):
    v=el(tag,**attrs);parent.append(v);return v


def dump(x):return E.tostring(x,encoding='utf-8',xml_declaration=True)


def tx(parent,size=1300,bold=False,color='17263B',tag='c:txPr'):
    t=sub(parent,tag);sub(t,'a:bodyPr');sub(t,'a:lstStyle');p=sub(t,'a:p')
    pp=sub(p,'a:pPr');r=sub(pp,'a:defRPr',sz=size,b=int(bold))
    fill=sub(r,'a:solidFill');sub(fill,'a:srgbClr',val=color)
    sub(r,'a:latin',typeface='Calibri');return t


def line_style(parent,color,width=12700,dash=None):
    sp=sub(parent,'c:spPr');ln=sub(sp,'a:ln',w=width)
    fill=sub(ln,'a:solidFill');sub(fill,'a:srgbClr',val=color.strip('#'))
    if dash:sub(ln,'a:prstDash',val=dash)
    return sp


def series_fill(parent,color):
    sp=sub(parent,'c:spPr');fill=sub(sp,'a:solidFill')
    sub(fill,'a:srgbClr',val=color.strip('#'));sub(sub(sp,'a:ln'),'a:noFill')


def cache(parent,tag,formula,values,numeric=False):
    q=sub(parent,tag);ref=sub(q,'c:numRef' if numeric else 'c:strRef')
    sub(ref,'c:f').text=formula
    cache=sub(ref,'c:numCache' if numeric else 'c:strCache')
    if numeric:sub(cache,'c:formatCode').text='General'
    sub(cache,'c:ptCount',val=len(values))
    for i,value in enumerate(values):sub(sub(cache,'c:pt',idx=i),'c:v').text=str(value)


def series(parent,d,j,e):
    n=len(e['categories']);col=chr(66+j);s=sub(parent,'c:ser')
    sub(s,'c:idx',val=j);sub(s,'c:order',val=j)
    cache(s,'c:tx',f"Sheet1!${col}$1",[d['name']])
    if d.get('line'):
        line_style(s,d['color'],19050,'sysDash');sub(sub(s,'c:marker'),'c:symbol',val='none')
    else:
        series_fill(s,d['color'])
        sub(s,'c:invertIfNegative',val=0)
        for i,color in enumerate(d.get('point_colors',[])):
            pt=sub(s,'c:dPt');sub(pt,'c:idx',val=i);series_fill(pt,color)
        labels=sub(s,'c:dLbls');sub(labels,'c:numFmt',formatCode=e['format'],sourceLinked=0)
        tx(labels,1300,True);sub(labels,'c:dLblPos',val='outEnd')
        for key,value in [('showLegendKey',0),('showVal',1),('showCatName',0),('showSerName',0),('showPercent',0),('showBubbleSize',0)]:sub(labels,'c:'+key,val=value)
    cache(s,'c:cat',f'Sheet1!$A$2:$A${n+1}',e['categories'])
    cache(s,'c:val',f'Sheet1!${col}$2:${col}${n+1}',d['values'],True)
    if d.get('line'):sub(s,'c:smooth',val=0)


def chart_xml(e):
    root=el('c:chartSpace');sub(root,'c:date1904',val=0);sub(root,'c:lang',val='en-US');sub(root,'c:roundedCorners',val=0)
    chart=sub(root,'c:chart');title=sub(chart,'c:title');rich=sub(sub(title,'c:tx'),'c:rich')
    sub(rich,'a:bodyPr');sub(rich,'a:lstStyle');p=sub(rich,'a:p');r=sub(p,'a:r')
    props=sub(r,'a:rPr',sz=1600,b=1)
    sub(sub(props,'a:solidFill'),'a:srgbClr',val='17263B')
    sub(props,'a:latin',typeface='Calibri');sub(r,'a:t').text=e['title']
    sub(title,'c:layout');sub(title,'c:overlay',val=0);sub(chart,'c:autoTitleDeleted',val=0)
    plot=sub(chart,'c:plotArea');sub(plot,'c:layout')
    bars=sub(plot,'c:barChart');sub(bars,'c:barDir',val='bar' if e['kind']=='bar' else 'col')
    sub(bars,'c:grouping',val='clustered');sub(bars,'c:varyColors',val=0)
    for j,d in enumerate(e['series']):
        if not d.get('line'):series(bars,d,j,e)
    sub(bars,'c:gapWidth',val=85);sub(bars,'c:overlap',val=0)
    sub(bars,'c:axId',val=100);sub(bars,'c:axId',val=200)
    if any(d.get('line') for d in e['series']):
        lines=sub(plot,'c:lineChart');sub(lines,'c:grouping',val='standard');sub(lines,'c:varyColors',val=0)
        for j,d in enumerate(e['series']):
            if d.get('line'):series(lines,d,j,e)
        sub(lines,'c:axId',val=100);sub(lines,'c:axId',val=200)
    cat=sub(plot,'c:catAx');sub(cat,'c:axId',val=100)
    sub(sub(cat,'c:scaling'),'c:orientation',val='maxMin' if e['kind']=='bar' else 'minMax')
    sub(cat,'c:delete',val=0);sub(cat,'c:axPos',val='l' if e['kind']=='bar' else 'b')
    sub(cat,'c:majorTickMark',val='none');sub(cat,'c:minorTickMark',val='none');sub(cat,'c:tickLblPos',val='low')
    line_style(cat,'B5BFC9',6350);tx(cat,1300)
    sub(cat,'c:crossAx',val=200);sub(cat,'c:crosses',val='autoZero');sub(cat,'c:auto',val=1)
    sub(cat,'c:lblAlgn',val='ctr');sub(cat,'c:lblOffset',val=100)
    val=sub(plot,'c:valAx');sub(val,'c:axId',val=200);sc=sub(val,'c:scaling')
    sub(sc,'c:orientation',val='minMax');sub(sc,'c:max',val=e['maximum']);sub(sc,'c:min',val=e['minimum'])
    sub(val,'c:delete',val=0);sub(val,'c:axPos',val='b' if e['kind']=='bar' else 'l')
    line_style(sub(val,'c:majorGridlines'),'DBDFE4',6350)
    sub(val,'c:numFmt',formatCode='0',sourceLinked=0);sub(val,'c:majorTickMark',val='none');sub(val,'c:minorTickMark',val='none')
    sub(val,'c:tickLblPos',val='nextTo');line_style(val,'B5BFC9',6350);tx(val,1200,color='566171')
    sub(val,'c:crossAx',val=100);sub(val,'c:crosses',val='max' if e['kind']=='bar' else 'autoZero')
    sub(val,'c:crossBetween',val='between');sub(val,'c:majorUnit',val=e['major'])
    if e['legend']:
        legend=sub(chart,'c:legend');sub(legend,'c:legendPos',val='b');sub(legend,'c:layout');sub(legend,'c:overlay',val=0);tx(legend,1200)
    sub(chart,'c:plotVisOnly',val=1);sub(chart,'c:dispBlanksAs',val='gap');sub(chart,'c:showDLblsOverMax',val=0)
    series_fill(root,'F8F7F4');tx(root,1300)
    external=sub(root,'c:externalData');external.set('{'+NS['r']+'}id','rId1');sub(external,'c:autoUpdate',val=0)
    return dump(root)


def xlsx(e):
    values=[['Model']+[s['name'] for s in e['series']]]
    for i,c in enumerate(e['categories']):values.append([c]+[s['values'][i] for s in e['series']])
    sheet=el('s:worksheet');sd=sub(sheet,'s:sheetData')
    for i,row in enumerate(values,1):
        r=sub(sd,'s:row',r=i)
        for j,v in enumerate(row):
            c=sub(r,'s:c',r=f'{chr(65+j)}{i}')
            if isinstance(v,(float,int)):sub(c,'s:v').text=str(v)
            else:c.set('t','inlineStr');sub(sub(c,'s:is'),'s:t').text=v
    wb=el('s:workbook');s=sub(sub(wb,'s:sheets'),'s:sheet',name='Sheet1',sheetId=1);s.set('{'+NS['r']+'}id','rId1')
    rels=el('pr:Relationships');sub(rels,'pr:Relationship',Id='rId1',Type=NS['r']+'/officeDocument',Target='xl/workbook.xml')
    wr=el('pr:Relationships');sub(wr,'pr:Relationship',Id='rId1',Type=NS['r']+'/worksheet',Target='worksheets/sheet1.xml')
    types=el('ct:Types');sub(types,'ct:Default',Extension='rels',ContentType='application/vnd.openxmlformats-package.relationships+xml')
    sub(types,'ct:Default',Extension='xml',ContentType='application/xml')
    sub(types,'ct:Override',PartName='/xl/workbook.xml',ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml')
    sub(types,'ct:Override',PartName='/xl/worksheets/sheet1.xml',ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as z:
        for n,v in [('xl/worksheets/sheet1.xml',sheet),('xl/workbook.xml',wb),('_rels/.rels',rels),('xl/_rels/workbook.xml.rels',wr),('[Content_Types].xml',types)]:z.writestr(n,dump(v))
    return stream.getvalue()


def main():
    spec=json.loads((DEST/'deck_content.json').read_text(encoding='utf-8'))
    with zipfile.ZipFile(BUILD/'candidate.pptx') as z:parts={n:z.read(n) for n in z.namelist()}
    content=E.fromstring(parts['[Content_Types].xml']);count=0
    for number,s in enumerate(spec['slides'],1):
        charts=[e for e in s['elements'] if e['type']=='chart']
        if not charts:continue
        spath=f'ppt/slides/slide{number}.xml';slide=E.fromstring(parts[spath]);tree=slide.find('.//p:spTree',NS)
        rpath=f'ppt/slides/_rels/slide{number}.xml.rels';rels=E.fromstring(parts[rpath])
        placeholders=[q for q in tree.findall('p:sp',NS) if q.find('p:nvSpPr/p:cNvPr',NS).get('name')=='NativeChartPlaceholder']
        assert len(placeholders)==len(charts)
        for e,old in zip(charts,placeholders):
            count+=1;rid=f'rIdLCChart{count}';frame=el('p:graphicFrame');nv=sub(frame,'p:nvGraphicFramePr')
            sub(nv,'p:cNvPr',id=old.find('p:nvSpPr/p:cNvPr',NS).get('id'),name=f'EditableChart{count}')
            sub(nv,'p:cNvGraphicFramePr');sub(nv,'p:nvPr');xf=sub(frame,'p:xfrm')
            sub(xf,'a:off',x=round(e['x']*12700),y=round(e['y']*12700));sub(xf,'a:ext',cx=round(e['w']*12700),cy=round(e['h']*12700))
            gd=sub(sub(frame,'a:graphic'),'a:graphicData',uri=NS['c']);c=sub(gd,'c:chart');c.set('{'+NS['r']+'}id',rid)
            index=list(tree).index(old);tree.remove(old);tree.insert(index,frame)
            sub(rels,'pr:Relationship',Id=rid,Type=NS['r']+'/chart',Target=f'../charts/chart{count}.xml')
            parts[f'ppt/charts/chart{count}.xml']=chart_xml(e)
            cr=el('pr:Relationships');sub(cr,'pr:Relationship',Id='rId1',Type=NS['r']+'/package',Target=f'../embeddings/LCChart{count}.xlsx')
            parts[f'ppt/charts/_rels/chart{count}.xml.rels']=dump(cr)
            parts[f'ppt/embeddings/LCChart{count}.xlsx']=xlsx(e)
            sub(content,'ct:Override',PartName=f'/ppt/charts/chart{count}.xml',ContentType='application/vnd.openxmlformats-officedocument.drawingml.chart+xml')
        parts[spath]=dump(slide);parts[rpath]=dump(rels)
    sub(content,'ct:Default',Extension='xlsx',ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    parts['[Content_Types].xml']=dump(content)
    target=DEST/'Team_5__Terry_Su__Simon_Kang__Kyle_Wang__Mark_Hu.pptx'
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for n,v in parts.items():z.writestr(n,v)
    print(f'Inserted {count} native charts with embedded editable workbooks.')


if __name__=='__main__':main()
