import json,sys,subprocess,tempfile,os,html,re,shutil,zipfile
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack

base=Path(__file__).resolve().parent
skills=Path(os.getenv("WB_SKILLS","/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/resources/plugins/workbuddy-builtin/skills"))
chrome=os.getenv("CHROME","/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
scripts=skills/"workbuddy-html/scripts"
sys.path.insert(0,str(scripts))
import workbench_create as wb
sys.path.insert(0,str(scripts/"database"))
from _db_types import validate_properties

def check(name,condition):
    if not condition: raise AssertionError(name)
    print("PASS",name)

with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    with zipfile.ZipFile(base/'my-policy-keeper.zip') as z:
        check("ZIP 完整性",not z.testzip())
        z.extractall(tmp)
    skill=tmp/'my-policy-keeper/skills/policy-keeper'
    template=skill/'assets/demo-index.html'
    check("模板一致",template.read_bytes()==(base/'demo.html').read_bytes())
    prepare=skill/'scripts/prepare.py'
    build=tmp/'deploy'
    subprocess.run([sys.executable,str(prepare),str(template),str(build),'--space-id','test_space','--parent-id','test_folder'],check=True)
    spec=json.loads((build/'spec.json').read_text())
    fields=list(spec['entities'][0]['properties'])
    check("空表 23 列",len(fields)==23 and not spec['entities'][0].get('records'))
    check("正式模板无示例","demo01" not in (build/"index.html").read_text())
    bad=tmp/"invalid.html"
    bad.write_text(template.read_text().replace("policy-display/v1.1","old-schema"))
    check("拒绝旧契约",subprocess.run([sys.executable,str(prepare),str(bad),str(tmp/'bad')],stderr=subprocess.DEVNULL).returncode!=0)
    wb.execute(spec,dry_run=True)
    dbid="mock_db_123456789012345678"
    private=tmp/"private.html"
    def tables(schemas):
        return {'policies':{'database_id':dbid,'space_id':'test_space','properties':schemas['policies']['properties']}},{}
    def upload(path,**kwargs):
        assert kwargs['databases']==[dbid]
        shutil.copyfile(path,private)
        return {'node_block_id':'mock_page','url':'https://workbuddy.cn/space/d/mock_page'}
    with ExitStack() as stack:
        for name,func in dict(create_tables=tables,import_page=upload,ensure_relations=lambda *a:{"confirmed":[dbid],"linked":[dbid],"missing":[],"unverified":[]},move_nodes=lambda *a:[]).items():
            stack.enter_context(patch.object(wb,name,func))
        stack.enter_context(patch('socket.socket.connect',side_effect=AssertionError('network disabled')))
        wb.execute(spec)
    page=private.read_text()
    check("模拟部署替换真实格式 ID",page.count(dbid)==2 and 'db:policies' not in page)
    demo=template.read_text()
    def browser(name,source,items,actions,mode="ok"):
        js="""
        const records=ITEMS,columns=COLS,mode=MODE;
        window.__SMART_PAGE__={database:{
          getSchema:async({databaseId})=>{if(databaseId!=='DBID'||mode==='offline')throw Error('offline');
            return {properties:columns.slice(0,mode==='bad'?-1:23).map(name=>({name,type:'text'}))}},
          query:async({startCursor})=>{let i=Number(startCursor||0);
            return {results:records.slice(i,i+2),hasMore:i+2<records.length,nextCursor:String(i+2)}}
        }};
        """.replace('ITEMS',json.dumps(items,ensure_ascii=False)).replace('COLS',json.dumps(fields,ensure_ascii=False)).replace('MODE',json.dumps(mode)).replace('DBID',dbid)
        test="""
        const verify=(condition)=>{if(!condition)throw Error('assertion failed')};
        const click=label=>Array.from(document.querySelectorAll('button')).find(x=>x.textContent===label).click();
        const body=()=>document.body.innerText;
        const done=msg=>{document.body.replaceChildren();let p=document.createElement('pre');p.textContent=msg;document.body.append(p)};
        (async()=>{try{await load(); ACTIONS;done('OK')}catch(e){done(String(e))}})();
        """.replace('ACTIONS',actions)
        content=source.replace('<script>\n\'use strict\'',"<script>"+js+"</script><script>\n'use strict'").replace('\nload()\n','\n'+test+'\n')
        path=tmp/'test.html'
        path.write_text(content)
        output=subprocess.check_output([chrome,'--headless','--virtual-time-budget=3000','--disable-background-networking','--disable-extensions','--user-data-dir='+str(tmp/'chrome'),'--dump-dom',path.as_uri()],stderr=subprocess.DEVNULL,text=True,timeout=30)
        match=re.search('<pre>(.*?)</pre>',output,re.S)
        if not match or match[1]!="OK":print(match[1] if match else output[-300:])
        check(name,match and match[1]=='OK')
    browser('演示、搜索、多人筛选、翻页、详情、日期、打印',demo,[],"""
        verify(rows.length===16 && document.querySelectorAll('tbody tr').length===10)
        click('下一页');verify(document.querySelectorAll('tbody tr').length===6)
        click('林晓薇');verify(filterRows().some(p=>p.主险被保人.includes('、')))
        click('清空筛选');let input=document.querySelector('input')
        for(let c of '陈明远'){input.value+=c;input.dispatchEvent(new Event('input'))}
        verify(!document.querySelector('.card .card') && filterRows().length>0)
        click('查看');verify(body().includes('示例记录'));click('关闭')
        click('保单重要日期');verify(body().includes('保障截止'))
        click('清空筛选');click('仅看待核对');verify(filterRows().length===1)
        window.print=()=>{};click('打印清单 / 另存 PDF');verify(document.querySelectorAll('#print tbody tr').length===1)
    """)
    browser('正式空态',page,[],"verify(body().includes('还没有保单') && rows.length===0)")
    original=tmp/'模拟原件.pdf'
    original.write_bytes(b'%PDF-1.4\n%mock\n%%EOF')
    before=original.read_bytes()
    def row(key,fee,frequency):
        return {'记录 ID':key,'保单号':'00'+key,'生效日期':'2020-01-01','保障期间原文':'终身','缴费方式':'期交','缴费频率':frequency,'合同每期总保费':fee,'币种':'CNY','主险被保人':'张三、李四','主险类型':'寿险','来源':'电子保单','文件标识':'https://workbuddy.cn/space/d/mockfile','原件名称':original.name}
    records=[row('1','5500','年缴'),row('2','100','月缴'),dict(row('3','10000',''),缴费方式='趸交'),dict(row('4','900','年缴'),保障截止日期='2021-01-01'),dict(row('5','400','年缴'),生效日期='2026-02-30')]
    check('批量写入字段类型',all(validate_properties({key:{'text':val} for key,val in r.items()}) for r in records))
    browser('多页读取、保费、日期、趸交、原件定位',page,records,"""
        verify(rows.length===5 && body().includes('6,700.00') && body().includes('10,000.00'))
        verify(body().includes('信息不全 1 条') && body().includes('日期范围外 1 条'))
        click('查看');verify(document.querySelector('dialog a').href==='https://workbuddy.cn/space/d/mockfile')
        click('关闭');click('李四');verify(filterRows().length===5)
    """)
    browser('拒绝不安全链接',page,[dict(records[0],文件标识='javascript:alert(1)')],"click('查看');verify(!document.querySelector('dialog a'))")
    browser('表头损坏',page,[],"verify(body().includes('清单字段不匹配'))",'bad')
    browser('服务不可用',page,[],"verify(body().includes('修复工作台'))",'offline')
    browser('重复 ID',page,records[:1]*2,"verify(body().includes('记录 ID 缺失或重复'))")
    browser('空白金额与币种分开',page,[dict(records[0],合同每期总保费=''),dict(records[1],币种='USD')],"verify(body().includes('USD 1,200.00')&&body().includes('信息不全 1 条'))")
    check('原件未写入',original.read_bytes()==before)
    # Exercise the installed database commands against an isolated in-memory transport.
    import batch_add_database_records as add
    import batch_update_database_records as edit
    import batch_delete_database_records as delete
    import query_database_record as query
    import io,contextlib
    data={}
    def transport(path,body,**options):
        assert body['databaseId']==dbid
        if 'batch-add' in path:
            for r in body['records']:
                data['row-'+r['记录 ID']['text']]={k:v['text'] for k,v in r.items()}
        elif 'batch-update' in path:
            for r in body['records']:
                data[r['recordId']].update({k:v['text'] for k,v in r['properties'].items()})
        elif 'batch-delete' in path:
            for rid in body['recordIds']:del data[rid]
        else:
            return {'results':[dict(r,_id=rid) for rid,r in data.items()],'hasMore':False}
        return {'results':[{'success':True}]}
    def command(module,*args):
        buf=io.StringIO()
        with patch.object(module,'db_post',transport),patch.object(sys,'argv',['test','--database-id',dbid,*args]),contextlib.redirect_stdout(buf):
            module.main()
        return json.loads(buf.getvalue())
    def current():
        return command(query)['results']
    def add_rows(candidates):
        existing={r['记录 ID'] for r in current()}
        payload=[{k:{'text':v} for k,v in r.items()} for r in candidates if r['记录 ID'] not in existing]
        if payload:command(add,'--records',json.dumps(payload))
    manual=dict(row('6','1200','年缴'),来源='手工录入',文件标识='',原件名称='')
    add_rows([records[0],records[1],manual])
    add_rows([records[0]])
    check('模拟追加、重复跳过、手工录入',len(current())==3)
    def change(rid,fields):
        command(edit,'--records',json.dumps([{'record_id':rid,'properties':{k:{'text':v} for k,v in fields.items()}}]))
    change('row-6',{'文件标识':records[0]['文件标识'],'原件名称':original.name,'来源':'手工录入，已关联电子保单'})
    change('row-2',{'合同每期总保费':'120'})
    check('模拟补传与纠错',len(current())==3 and data['row-2']['合同每期总保费']=='120' and data['row-6']['文件标识'])
    browser('重新打开页面核对写入结果',page,current(),"verify(rows.length===3 && body().includes('8,140.00'))")
    def remove(confirmed):
        if confirmed:command(delete,'--record-ids',json.dumps(['row-1']))
    remove(False)
    check('模拟未确认保留记录',len(current())==3)
    remove(True)
    check('模拟确认后仅移除目标行',len(current())==2 and 'row-1' not in data and data['row-2']['文件标识']==records[0]['文件标识'])
    browser('移除后刷新，其他记录保留',page,current(),"verify(rows.length===2 && body().includes('2,640.00'))")
    check('共享原件名称、位置和内容不变',original.read_bytes()==before)
