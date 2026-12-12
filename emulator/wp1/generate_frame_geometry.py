from pathlib import Path
import json, math
ROOT=Path(__file__).resolve().parents[2]
def generate():
    spec=json.loads((ROOT/'emulator/wp1/frame-geometry.json').read_text())
    x,y,w,h=spec['bounds'];polygon=[];curves=[]
    for name,start in [('top-left',180),('top-right',270),('bottom-right',0),('bottom-left',90)]:
        c=spec['corners'][name];curve=[]
        for step in range(41):
            angle=math.radians(start+step*90/40)
            point=[round((c['cx']+c['radius']*math.cos(angle)-x)/w,9),round((c['cy']+c['radius']*math.sin(angle)-y)/h,9)]
            curve.append(point);polygon.append(point)
        curves.append(curve)
    exported={'basis':spec['basis'],'artworkSize':spec['artworkSize'],'bounds':spec['bounds'],'polygon':polygon}
    web=ROOT/'emulator/web'
    (web/'wp1-geometry.mjs').write_text('export const geometry = '+json.dumps(exported,separators=(',',':'))+';\nexport function screenPath(context,x,y,width,height) {\n  context.beginPath();\n  geometry.polygon.forEach(([px,py],i) => context[i ? "lineTo" : "moveTo"](x+px*width,y+py*height));\n  context.closePath();\n}\n',encoding='utf-8',newline='\n')
    clip='polygon('+','.join(f'{px*100:.6f}% {py*100:.6f}%' for px,py in polygon)+')'
    css='''body[data-model="wp1"] .case,
body[data-model="wp1"] .bezel { aspect-ratio: 410 / 502; border-radius: 32% / 26%; }
body[data-model="wp1"] #panel { border-radius: 0; clip-path: CLIP; }
body[data-model="wp1"] .case[data-frame] { --bezel-width: WIDTH%; --bezel-center: CENTER%; --screen-width: 100%; }
body[data-model="wp1"] .case[data-frame]:not(.frameless) { aspect-ratio: 1; }
body[data-model="wp1"] .case[data-frame]:not(.frameless) .bezel { left: LEFT%; aspect-ratio: W / H; border-radius: 0; clip-path: CLIP; }
body[data-model="wp1"] .case[data-frame]:not(.frameless) #panel { height: 100%; }
'''.replace('CLIP',clip).replace('WIDTH',str(w/1144*100)).replace('CENTER',str((y+h/2)/1144*100)).replace('LEFT',str((x+w/2)/1144*100)).replace('W / H',f'{w} / {h}')
    (web/'wp1.css').write_text(css,encoding='utf-8',newline='\n')
    rows=[]
    for row in range(502):
        cy=(row+.5)/502;crossings=[]
        for a,b in zip(polygon,polygon[1:]+polygon[:1]):
            if min(a[1],b[1])<=cy<max(a[1],b[1]):crossings.append(a[0]+(cy-a[1])*(b[0]-a[0])/(b[1]-a[1]))
        rows.append([max(0,math.ceil(min(crossings)*410-.5)),min(410,math.floor(max(crossings)*410-.5)+1)] if crossings else [0,0])
    outer=spec['caseContours']['outer']
    outer_left=min(v['cx']-v['radius'] for k,v in outer.items() if 'left' in k)
    outer_top=min(v['cy']-v['radius'] for k,v in outer.items() if 'top' in k)
    outer_right=max(v['cx']+v['radius'] for k,v in outer.items() if 'right' in k)
    outer_bottom=max(v['cy']+v['radius'] for k,v in outer.items() if 'bottom' in k)
    inset_x=6+(x-outer_left)*410/w;inset_y=6+(y-outer_top)*502/h
    tcl=f'set wp1InsetX {inset_x:.4f}\nset wp1InsetY {inset_y:.4f}\n.panel configure -width {math.ceil((outer_right-outer_left)*410/w+12)} -height {math.ceil((outer_bottom-outer_top)*502/h+12)}\n.panel delete case\n'
    for key,color in [('outer','#303030'),('glass','#050505')]:
        points=[]
        for name,start in [('top-left',180),('top-right',270),('bottom-right',0),('bottom-left',90)]:
            c=spec['caseContours'][key][name]
            for step in range(41):
                angle=math.radians(start+step*90/40)
                points.extend([(c['cx']+c['radius']*math.cos(angle)-x)*410/w+inset_x,(c['cy']+c['radius']*math.sin(angle)-y)*502/h+inset_y])
        tcl+='.panel create polygon '+' '.join(f'{v:.4f}' for v in points)+f' -fill {color} -outline #5e5e5e -width 1 -tags case\n'
    tcl+='.panel lower case\nforeach item [.panel find all] {if {[.panel type $item] eq "image"} {.panel coords $item $wp1InsetX $wp1InsetY}}\n'
    tcl+='set wp1MaskRows {'+' '.join('{%d %d}'%tuple(r) for r in rows)+'}\n'
    for curve,corner in zip(curves,[(0,0),(1,0),(1,1),(0,1)]):
        points=[corner]+curve+[corner]
        coords=' '.join(f'{px*410+inset_x:.4f} {py*502+inset_y:.4f}' for px,py in points)
        tcl+=f'.panel create polygon {coords} -fill #050505 -outline {{}} -tags wp1-mask\n'
    (ROOT/'src/cmf_watch_utils/emu/wp1-mask.tcl').write_text(tcl,encoding='utf-8',newline='\n')
    return exported,rows
if __name__=='__main__':generate()
