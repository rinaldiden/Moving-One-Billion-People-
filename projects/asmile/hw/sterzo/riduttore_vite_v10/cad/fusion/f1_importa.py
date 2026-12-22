# Fusion (ZioBridge): documento LEGGERO nuovo «Riduttore v10 ruote» con la ruota v8 importata (69 MB) -> base per V1 e V2
import adsk.core, adsk.fusion, os
SRC = os.path.expanduser('~/progetti/doppio/fusion/progetti/riduttore-vite-reversibile/produzione_v8/ruota_v8_z60_m1.25_CuSn12_foro18.step')
def run(_ctx):
    app = adsk.core.Application.get()
    for d in app.documents:
        if d.name.startswith('Riduttore v10 ruote'):
            print('gia aperto'); return
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    des = adsk.fusion.Design.cast(app.activeProduct)
    des.designType = adsk.fusion.DesignTypes.DirectDesignType       # niente timeline: piu' leggero
    im = app.importManager
    opt = im.createSTEPImportOptions(SRC)
    im.importToTarget(opt, des.rootComponent)
    tot = 0
    for o in des.rootComponent.allOccurrences:
        for b in o.component.bRepBodies:
            bb = b.boundingBox
            print(o.component.name, b.name, 'facce', b.faces.count, 'vol %.3f cm3' % b.volume, 'z %.2f..%.2f' % (bb.minPoint.z * 10, bb.maxPoint.z * 10), 'r %.2f' % (bb.maxPoint.x * 10))
    for b in des.rootComponent.bRepBodies:
        print('root', b.name, b.faces.count, b.volume)
