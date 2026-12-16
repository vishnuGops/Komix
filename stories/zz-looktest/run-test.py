import sys,time; sys.path.insert(0,str(__import__('pathlib').Path(__file__).parents[2]/'core/engine'))
from project import Episode; import forge,lettering
names=['house','look-oil','look-retro','look-ember','look-noir','look-fantasy','look-daylight','look-gloom','look-film','look-zimage','look-klein']
import itertools
eps=[Episode('zz-looktest',n) for n in names]
# One Forge per model, so each model's memory is given back before the next.
for ck,group in itertools.groupby(eps,key=lambda e:e.cfg['forge']['checkpoint']):
    group=list(group)
    with forge.running(group[0].cfg):
        for e in group:
            jobs=[]
            for pg in e.pages:
                b=e.boxes(pg)
                for p in pg['panel']:
                    f=e.out/'panels'/f"{p['id']}_s1000.png"
                    if not f.exists(): jobs.append((f,forge.request_body(e,p,b[p['id']],1000)))
            print('##',e.name,flush=True)
            try: forge.generate(e,jobs)
            except Exception as x: print('FAILED',e.name,x,flush=True)
            lettering.render_page(e,e.pages[0]).save(e.out/'pages/01.png')
print('ALL DONE')
