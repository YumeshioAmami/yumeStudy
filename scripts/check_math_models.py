from math import isclose, sqrt, pi
from backend.pack_catalog import PACKS
import json
tools = PACKS['high_school_math']['tools']
covered = set()
def run(name, model=None, **args):
    title, schema, _, fn = tools[name]
    if model: args = {'scenario':{'model':model, **args}}
    artifact = fn(schema.model_validate(args)).artifact
    assert artifact.mime_type == 'application/vnd.yumestudy.math+json'
    json.dumps(artifact.data, allow_nan=False)
    covered.add(name)
    return artifact.data
def vals(output): return [r['value'] for r in output['readings']]
sets=run('math_sets','finite_sets',a=[1,2],b=[2,3],universe=[1,2,3,4])
assert all(point['label'].endswith('：1') for point in sets['plots'][0]['markers'])
assert run('math_sets','finite_sets',a=[],b=[])['equations']==['A ⊆ B：是','B ⊆ A：是']
assert ['反例','1/4'] in run('math_sets','intervals',a=[-2,1],b=[0,3],a_closed=[True,False],b_closed=[False,True],proposition='x',threshold=.5)['rows']
conditions=run('math_sets','conditions',p={'left':'x','right':'2','operator':'>'},q={'left':'x','right':'1','operator':'>'})
assert conditions['equations'][-1]=='P 是 Q 的充分条件。'
assert conditions['rows']==[['P ⇒ Q','成立','EmptySet'],['Q ⇒ P','不成立','Interval.Lopen(1, 2)']]
conditions=run('math_sets','conditions',domain=[0,None],p={'left':'x^2','right':'4','operator':'>='},q={'left':'x','right':'2','operator':'>='})
assert conditions['equations'][-1]=='P 是 Q 的充要条件。'
conditions=run('math_sets','conditions',p={'left':'x','right':'1','operator':'>'},q={'left':'x','right':'2','operator':'>'})
assert conditions['equations'][-1]=='P 是 Q 的必要条件。'
conditions=run('math_sets','conditions',p={'left':'x','operator':'>'},q={'left':'x','operator':'<'})
assert all(row[1]=='不成立' for row in conditions['rows'])
assert run('math_sets','finite_proposition',domain=[0,1],expression='x',comparison='>',threshold=0)['equations'][-2:]==[
    '全称命题的否定 ∃x ¬P(x)：真','存在命题的否定 ∀x ¬P(x)：假']
assert run('math_equations',relation={'left':'(x^2-1)/(x-1)','operator':'>=','right':'2'})['equations'][-1].endswith('Interval.open(1, oo)')
assert run('math_equations',relation={'left':'sqrt(x+2)','right':'x'})['rows'][1][-1] == '2 = 2'
bisect=run('math_equations',bisection={'expression':'x^2+x-1','x_min':0,'x_max':1,'tolerance':1e-6})
root,error=vals(bisect)
assert abs(root-(sqrt(5)-1)/2) <= error <= 1e-6 and len(bisect['rows'])==19
assert vals(run('math_equations',bisection={'expression':'x-1','x_min':1,'x_max':4}))==[1,0]
for args,expected in [
    ({'mode':'fixed_product','value':9},['3','3','6']),
    ({'mode':'fixed_product','value':9,'x_min':4},['4','9/4','25/4']),
    ({'mode':'fixed_sum','value':10,'x_max':3},['3','7','21']),
    ({'mode':'fixed_sum','value':10,'x_min':5,'x_max':5},['5','5','25']),
]:
    assert run('math_equations',am_gm=args)['rows']==[expected]
family=run('math_equations',quadratic_family={'a':[1,0],'b':[0,1],'c':[1,0]})
assert [row[:2] for row in family['rows']]==[
    ['两个实根','Union(Interval.open(-oo, -2), Interval.open(2, oo))'],
    ['一个重根','{-2, 2}'],['无实根','Interval.open(-2, 2)']]
family=run('math_equations',quadratic_family={'a':[0,1],'b':[-1,0],'c':[0,0]})
assert family['rows'][-1]==['降为一次方程','{0}','0']
family=run('math_equations',quadratic_family={'a':[0,0],'b':[0,0],'c':[0,1]})
assert family['rows'][-1]==['恒等式','{0}','任意实数']
for tool,model,args,message in [
    ('math_sets','conditions',{'p':{'left':'1/x','right':'0','operator':'>'},'q':{'left':'x','right':'0','operator':'>'}},'论域'),
    ('math_equations',None,{'bisection':{'expression':'1/x','x_min':-1,'x_max':1}},'连续'),
]:
    try:
        run(tool,model,**args)
    except ValueError as error:
        assert message in str(error)
    else:
        raise AssertionError(f'{tool} should reject {args}')
f=run('math_function_plot',x_min=-2,x_max=4,functions=[{'label':'f','expression':'1/(x-1)'},{'label':'g','expression':'1'}],queries=[1,2])
assert ['f 与 g 交点','2','1'] in f['rows'] and f['plots'][0]['vertical_lines']==[1]
assert vals(run('math_function_plot',a=1,b=-2,c=-3,x_min=-3,x_max=5,queries=[2]))==[-4,-1,3,-3]
f=run('math_function_plot',x_min=-2,x_max=2,
      functions=[{'label':'f','expression':'x^2'},{'label':'g','expression':'1/x'}],
      analyze_properties=True,mark_intersections=False)
assert 'f 在窗口内的奇偶性：偶函数' in f['equations'] and 'f 在窗口内的值域：Interval(0, 4)' in f['equations']
assert 'g 在窗口内的奇偶性：奇函数' in f['equations']
assert 'g 在窗口内的值域：Union(Interval(-oo, -1/2), Interval(1/2, oo))' in f['equations']
f=run('math_function_plot',x_min=-2,x_max=4,inverse_base=.5,queries=[.5,2])
assert '互为反函数' in f['equations'][0] and vals(f)[1:4]==[.25,1,-1]
try:
    run('math_function_plot',x_min=-2,x_max=4,inverse_base=1)
except ValueError as error:
    assert '不等于 1' in str(error)
else:
    raise AssertionError('expected base 1 to be rejected')
assert vals(run('math_derivative',expression='x^3-3*x',x_min=-1,x_max=3,tangent_at=0))==[-2,18,-3]
assert vals(run('math_derivative',expression='abs(x)',x_min=-2,x_max=3))==[0,3]
d=run('math_derivative',expression='x^2',x_min=0,x_max=2,tangent_at=1,secant_steps=[-.5,.1])
assert '差商 Δy/h = h + 2' in d['equations'] and ['差商 h = 1/10','端点 x = 11/10，斜率 = 21/10'] in d['rows']
d=run('math_derivative',expression='abs(x)',x_min=-2,x_max=2,tangent_at=0,secant_steps=[-.5,.5])
assert d['equations'][-3:]==['差商左极限 = -1','差商右极限 = 1','切线斜率不存在。']
family=run('math_derivative',cubic_family={'a':1,'c':[0,-3]})
assert family['rows']==[
    ['Δ > 0','Interval.open(0, oo)','x₁ = -sqrt(m)；x₂ = sqrt(m)',
     '(−∞, x₁) 严格递增；(x₁, x₂) 严格递减；(x₂, +∞) 严格递增','x₁ 极大，x₂ 极小'],
    ['Δ = 0','{0}','x = 0','全实轴严格递增','无极值'],
    ['Δ < 0','Interval.open(-oo, 0)','无驻点','全实轴严格递增','无极值']]
family=run('math_derivative',cubic_family={'a':-1,'c':[0,3]})
assert family['rows'][0][-1]=='x₁ 极小，x₂ 极大'
t=run('math_trigonometry','triangle',kind='ssa',a=1,b=sqrt(3),A=30)
assert len(t['rows'])==2 and all(isclose(row[3],z) for row,z in zip(t['rows'],[2,1]))
identity=run('math_trigonometry','identity',left='sin(2*x)',right='2*sin(x)*cos(x)',x_min=-2,x_max=2)
assert identity['equations'][-1]=='差式化简：0' and identity['note']=='两式在共同定义域内恒等。'
identity=run('math_trigonometry','identity',left='tan(x)',right='sin(x)/cos(x)',x_min=1,x_max=2)
assert 'pi/2' in identity['rows'][-1][1] and identity['note']=='两式在共同定义域内恒等。'
identity=run('math_trigonometry','identity',left='sin(x)',right='cos(x)',x_min=0,x_max=1)
assert identity['rows'][-1]==['反例','x = 0，左式减右式 = -1']
assert run('math_trigonometry','angle_units',angle=.25,unit='pi_multiple')['rows']==[
    ['角度','45'],['弧度','pi/4'],['cos θ','sqrt(2)/2'],['sin θ','sqrt(2)/2'],['tan θ','1']]
assert run('math_trigonometry','angle_units',angle=90,unit='degrees')['rows'][-1]==['tan θ','未定义']
wave=run('math_trigonometry','trigonometry',kind='sin',amplitude=-3,omega=2,shift=5,x_min=0,x_max=3,query=0)
assert vals(wave)==[pi,3] and wave['rows'][0]==[0,5]
assert run('math_vectors_complex','vectors',u=[3,4],v=[2,0])['rows'][-2:]==[['投影',3,0],['垂直分量',0,4]]
assert vals(run('math_vectors_complex','vectors',u=[1,0],v=[0,2]))==[0,90]
assert vals(run('math_vectors_complex','vectors',u=[1,0],v=[-2,0]))==[-2,180]
assert vals(run('math_vectors_complex','complex',z=[3,4],w=[1,-1],operation='multiply'))==[7,1]
assert run('math_vectors_complex','polar',z=[-1,0])['equations'][-1]=='z = (1)[cos(pi) + i sin(pi)]'
assert vals(run('math_vectors_complex','polar',z=[0,0]))==[0]
basis=run('math_vectors_complex','basis',target=[5,4],basis=[[1,0],[1,2]])
assert [row[2] for row in basis['rows']]==['3','2']
basis=run('math_vectors_complex','basis',target=[4,5,6],basis=[[1,0,0],[1,1,0],[0,1,1]])
assert [row[2] for row in basis['rows']]==['5','-1','6']
try:
    run('math_vectors_complex','basis',target=[5,4],basis=[[1,1],[2,2]])
except ValueError as error:
    assert '线性相关' in str(error)
else:
    raise AssertionError('expected singular basis to be rejected')
c=run('math_conics','conic',kind='ellipse',a=5,b=3,line=[1,0,5])
assert ['位置关系','相切',''] in c['rows'] and c['readings'][0]['value']==.8
for center,radius,expected,points in [
    ([4,0],3,'相交',[['两圆交点','2','-sqrt(5)'],['两圆交点','2','sqrt(5)']]),
    ([6,0],3,'外切',[['两圆交点','3','0']]),
    ([2,0],1,'内切',[['两圆交点','3','0']]),
    ([0,0],2,'内含',[]),
    ([0,0],3,'重合',[]),
    ([7,0],3,'外离',[]),
]:
    c=run('math_conics','conic',kind='circle',a=3,second_circle={'center':center,'radius':radius})
    assert ['两圆位置关系',expected,''] in c['rows']
    assert [row for row in c['rows'] if row[0]=='两圆交点']==points
line=run('math_conics','line_distance',line=[3,4,8],point=[2,3])
assert vals(line)==[2] and line['rows'][-1]==['垂足','4/5','7/5']
line=run('math_conics','line_distance',line=[3,4,8],second_line=[6,8,36])
assert vals(line)==[2] and line['equations'][-2]=='两线平行'
line=run('math_conics','line_distance',line=[3,4,8],second_line=[-6,-8,-16])
assert vals(line)==[0] and line['equations'][-2]=='两线重合'
line=run('math_conics','line_distance',line=[0,1,3],point=[2,3])
assert vals(line)==[0] and line['equations'][-2]=='点在直线上'
assert run('math_conics','line_equation',point=[1,2],second_point=[3,6])['equations'][-1]=='斜截式：y = 2*x'
assert run('math_conics','line_equation',point=[1,2],second_point=[1,6])['equations'][-1]=='竖直线：x = 1'
assert run('math_conics','circle_equation',coefficients=[-4,2,-4])['equations'][-2:]==['圆心 = (2, -1)','半径 = 3']
assert run('math_conics','circle_equation',coefficients=[-4,2,5])['plots'][0]['markers'][0]['label']=='退化点'
assert '没有实点' in run('math_conics','circle_equation',coefficients=[0,0,1])['note']
assert run('math_conics','conic_equation',kind='ellipse',focus=[-4,0],second_focus=[4,0],axis_length=10)['equations'][0]=='标准式：x**2/25 + y**2/9 = 1'
c=run('math_conics','conic_equation',kind='parabola',focus=[0,0],directrix_axis='x',directrix_at=4)
assert c['equations'][0]=='标准式：y**2 = -8*(x - 2)' and c['rows'][0]==['顶点','2','0']
try:
    run('math_conics','conic_equation',kind='hyperbola',focus=[-2,0],second_focus=[2,0],axis_length=4)
except ValueError as error:
    assert '焦距与轴长' in str(error)
else:
    raise AssertionError('expected a degenerate conic to be rejected')
spatial=run('math_spatial','spatial',mode='point_plane',u=[1,1,3],v=[1,2,2],offset=3)
assert isclose(vals(spatial)[0],2) and spatial['rows'][1] == ['垂足','1/3','-1/3','5/3']
spatial=run('math_spatial','spatial',mode='line_line',u=[1,0,0],v=[0,1,0],origin=[0,0,0],second_origin=[1,1,2])
assert vals(spatial)==[90,2] and spatial['rows']==[['直线一垂足','1','0','0'],['直线二垂足','1','0','2']]
assert spatial['equations']==['位置关系：异面']
spatial=run('math_spatial','spatial',mode='line_plane',u=[1,0,1],v=[0,0,1],origin=[0,2,0],offset=3)
assert vals(spatial)==[45,0] and spatial['rows']==[['交点','3','2','3']]
spatial=run('math_spatial','spatial',mode='plane_plane',u=[1,0,0],v=[0,1,0],offset=2,second_offset=3)
assert vals(spatial)==[90,0] and spatial['rows']==[['交线上一点','2','3','0']]
assert spatial['equations'][-1]=='交线 X = (2, 3, 0) + t(0, 0, 1)'
projection=run('math_spatial','vector_projection',vector=[2,3,4],direction=[1,1,0],onto='plane')
assert projection['rows'][-2:]==[['垂直于方向的分量','-1/2','1/2','4'],['投影','-1/2','1/2','4']]
assert projection['equations']==['两分量的数量积 = 0']
projection=run('math_spatial','vector_projection',vector=[2,3,4],direction=[1,1,0],onto='line')
assert projection['rows'][-1]==['投影','5/2','5/2','0']
spatial=run('math_spatial','spatial',mode='plane_plane',u=[0,0,2],v=[0,0,-1],offset=4,second_offset=1)
assert vals(spatial)==[0,3] and spatial['equations']==['位置关系：平行']
assert isclose(vals(run('math_spatial','solid',kind='tetrahedron',width=3))[1],27/(6*sqrt(2)))
for inputs,expected in [
    (dict(kind='pyramidal_frustum',sides=4,width=4,top_width=2,height=3),(20+12*sqrt(10),28)),
    (dict(kind='conical_frustum',radius=3,top_radius=1,height=4),((10+8*sqrt(5))*pi,52*pi/3)),
    (dict(kind='conical_frustum',radius=3,top_radius=3,height=4),(42*pi,36*pi)),
]:
    assert all(isclose(result,want) for result,want in zip(vals(run('math_spatial','solid',**inputs))[:2],expected))
for cap,options,expected in [
    ('cone',{'cone_height':4},[48*pi,48*pi,9*pi]),
    ('hemisphere',{},[51*pi,54*pi,9*pi]),
]:
    solid=run('math_spatial','stacked_solid',radius=3,cylinder_height=4,cap=cap,**options)
    assert all(isclose(result,want) for result,want in zip(vals(solid),expected))
seq=run('math_sequences','sequence',kind='recurrence',first=2,count=5,recurrence='2*a+1')
assert seq['rows'][-1]==[5,'47','88'] and 'a_n = (-1) + (3)·(2)^(n−1)' in seq['equations'][0]
seq=run('math_sequences','sequence',kind='recurrence',first=2,count=5,recurrence='a+3')
assert seq['rows'][-1]==[5,'14','40'] and 'a_n = 2 + (n−1)·(3)' in seq['equations'][0]
seq=run('math_sequences','sequence',kind='geometric',first=2,count=5,step=1)
assert seq['rows'][-1]==[5,'2','10'] and seq['equations'][-1]=='S_n = (2)n'
for method,options,expected in [
    ('telescoping',{},'3/4'),
    ('shift_subtract',{'ratio':2},'17'),
    ('shift_subtract',{'ratio':1},'6'),
]:
    assert run('math_sequences','summation',method=method,count=3,**options)['equations'][-1]==f'逐项求和 = {expected}'
assert run('math_sequences','induction_sum',term='n^2',claim='n*(n+1)*(2*n+1)/6')['note']=='起点与归纳步骤均成立。'
assert '未通过' in run('math_sequences','induction_sum',term='n^2',claim='n')['note']
assert run('math_probability','bayes',priors=[.5,.5],likelihoods=[.75,.25])['rows'][0][-1]=='3/4'
assert run('math_probability','multiplication',first=.4,conditional_probabilities=[.25])['equations']==['P(共同发生) = 1/10']
chain=run('math_probability','multiplication',first=.4,conditional_probabilities=[0,.5])
assert vals(chain)==[0] and len(chain['rows'])==2 and '无定义' in chain['note']
for a,b,mutual,independent in [
    (['2','4','6'],['5','6'],'不互斥','独立'),
    (['2'],['3'],'互斥','不独立'),
    ([],['3'],'互斥','独立'),
]:
    events=run('math_probability','sample_space',outcomes=list('123456'),event_a=a,event_b=b)
    assert ['互斥性',mutual] in events['rows'] and ['独立性',independent] in events['rows']
assert vals(run('math_probability','observed_frequency',observations=[True,False,True,False,True]))==[5,3,.6]
assert run('math_probability','counting',kind='binomial',n=4,k=2,a=2,b=-1)['equations'][-1]=='x^2 的系数 = 24'
assert run('math_probability','grouped_selection',sizes=[4,5],count=3,minimums=[1,1])['equations']==['选择 3 人的方案数 = 70']
assert run('math_probability','grouped_selection',sizes=[4,5],count=1,minimums=[1,1])['equations']==['选择 1 人的方案数 = 0']
assert vals(run('math_distributions','distribution',kind='hypergeometric',population=5,successes=2,n=2,trials=200,seed=12))==[.8,.36]
assert vals(run('math_distributions','distribution',kind='binomial',n=4,p=.5,bounds=[1,3]))==[2,1,.875]
assert vals(run('math_distributions','distribution',kind='binomial',n=4,p=1,bounds=[4,4]))==[4,0,1]
assert isclose(vals(run('math_distributions','distribution',kind='normal',bounds=[-1,1]))[-1],.6826894921370859)
assert vals(run('math_distributions','distribution',kind='normal',bounds=[0,0]))[-1]==0
st=run('math_statistics','regression',points=[[1,2],[2,3],[3,5]],predict=4)
assert [row[-1] for row in st['rows']]==['1/6','-1/3','1/6']
assert vals(st)[:2]==[1.5,1/3]
assert vals(st)[-1]==19/3
assert vals(run('math_statistics','regression',points=[[1,3],[2,3],[3,3]]))==[0,3]
chi=vals(run('math_statistics','independence',table=[[20,10],[10,20]]))
assert isclose(chi[0],20/3) and chi[1]==1 and abs(chi[2]-.00982)<.00001
assert '拒绝独立性假设' in run('math_statistics','independence',table=[[20,10],[10,20]],alpha=.05)['note']
assert '无法依据' in run('math_statistics','independence',table=[[1,0],[0,1]],alpha=.05)['note']
st=run('math_statistics','stratified_allocation',populations=[320,180],sample_size=50)
assert [row[-1] for row in st['rows']]==[32,18]
st=run('math_statistics','stratified_allocation',populations=[1,1,1],sample_size=2)
assert [row[-1] for row in st['rows']]==[1,1,0] and '未抽到' in st['note']
st=run('math_statistics','stratified_summary',strata=[{'size':32,'mean':173.5,'variance':17},{'size':18,'mean':163.83,'variance':30.03}])
assert vals(st)==[50,170.0188,43.23525056]
st=run('math_statistics','summary',data=[1,2,2,4,4],percentiles=[20,80,100])
assert vals(st)[7:11]==[3,1.5,4,4] and st['equations']==['最高频值：2、4（频数 2）']
for data in ([7],[7,7,7]):
    st=run('math_statistics','summary',data=data,percentiles=[0,100])
    assert vals(st)[6:10]==[0,0,7,7] and st['plots'][0]['discrete']
hist=run('math_statistics','summary',data=[0,1,2,3,4],bins=2,histogram='density')
assert hist['rows']==[[0,2,2,.4,.2],[2,4,3,.6,.3]]
assert run('math_statistics','summary',data=[7,7],histogram='density')['plots'][0]['curves'][0]['points']==[(7,1)]
sample_args=dict(population=[1,2,2,4],sample_size=4,seed=42)
st=run('math_statistics','random_sample',**sample_args)
assert vals(st)==[4,2.25,1.1875] and sorted(row[1] for row in st['rows'])==[1,2,3,4]
assert run('math_statistics','random_sample',**sample_args)['rows']==st['rows']
try:
    run('math_statistics','random_sample',population=[1],sample_size=2)
except ValueError as error:
    assert '不能大于' in str(error)
else:
    raise AssertionError('expected oversampling to be rejected')
assert len(covered)==12
for mode in ('point_plane', 'point_line', 'line_line', 'line_plane', 'plane_plane'):
    inputs = dict(u=[1,1,3], v=[1,2,2])
    if mode in ('line_line', 'line_plane'):
        inputs.update(origin=[1,0,0])
    if mode == 'line_line':
        inputs.update(second_origin=[1,1,2])
    if mode in ('point_plane', 'line_plane', 'plane_plane'):
        inputs.update(offset=3)
    if mode == 'plane_plane':
        inputs.update(second_offset=2)
    data = run('math_spatial','spatial',mode=mode,**inputs)
    assert bool(data['spatial_figure']['faces']) == ('plane' in mode)
    assert all(len(point) == 3 for path in data['spatial_figure']['paths'] for point in path['points'])
    assert len(data['plots'][0]['curves']) == len(data['spatial_figure']['paths'])
    if mode.startswith(('line_', 'plane_')):
        angle_only = run('math_spatial','spatial',mode=mode,u=inputs['u'],v=inputs['v'])
        assert sum(path['arrow'] for path in angle_only['spatial_figure']['paths']) == 2

for kind in ('cuboid', 'prism', 'pyramid', 'cylinder', 'cone', 'sphere', 'tetrahedron',
             'conical_frustum', 'pyramidal_frustum'):
    data = run('math_spatial','solid',kind=kind,top_radius=2,top_width=2)
    assert data['plots'][0]['curves'] and data['spatial_figure']['faces']
    assert all(len(face['points']) >= 3 and not face['translucent'] for face in data['spatial_figure']['faces'])
for cap in ('cone','hemisphere'):
    data = run('math_spatial','stacked_solid',cap=cap,radius=2,cylinder_height=3,cone_height=4)
    assert any(path['label'] == '拼接圆' and all(p[2] == 3 for p in path['points'])
               for path in data['spatial_figure']['paths'])
for onto in ('line','plane'):
    data = run('math_spatial','vector_projection',onto=onto,vector=[2,3,4],direction=[1,1,0])
    path = next(path for path in data['spatial_figure']['paths'] if path['label'] == '投影')
    assert path['arrow'] and path['points'][-1] == ((2.5,2.5,0) if onto == 'line' else (-.5,.5,4))
basis3 = run('math_vectors_complex','basis',target=[3,2,1],basis=[[1,0,0],[0,1,0],[0,0,1]])
assert basis3['spatial_figure']['paths'][-1]['points'][-1] == (3,2,1)
basis2 = run('math_vectors_complex','basis',target=[3,2],basis=[[1,0],[0,1]])
assert 'spatial_figure' not in basis2
print('PASS: all 12 tools, benchmark and boundary cases, and all spatial variants')
