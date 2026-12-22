# Fusion (ZioBridge): UNA booleana per chiamata sui corpi della ruota v8 importata (documento leggero, direct design).
# Uso: exec di questo file + chiamata a una funzione. Coordinate in mm nel sistema del componente (z locale = z globale + 7).
import adsk.core, adsk.fusion, math
app = adsk.core.Application.get()
tm = adsk.fusion.TemporaryBRepManager.get()


def _des():
    """il documento con la ruota v8 importata, anche se non e' quello attivo (non lo attivo: Fusion e' condiviso)."""
    for d in app.documents:
        try:
            des = adsk.fusion.Design.cast(d.products.itemByProductType('DesignProductType'))
        except Exception:
            continue
        if des and any(o.component.name == 'ruota V2 CuAl' for o in des.rootComponent.occurrences):
            return des
    raise RuntimeError('documento delle ruote v10 non trovato')


def _sorgente(des):
    for o in des.rootComponent.allOccurrences:
        if o.component.name.startswith('ruota v8'):
            return o.component.bRepBodies.item(0)
    raise RuntimeError('ruota v8 non trovata')


def comp(nome):
    des = _des()
    _sorgente(des)                                  # documento giusto attivo, altrimenti errore
    for o in des.rootComponent.occurrences:
        if o.component.name == nome:
            return o.component
    o = des.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    o.component.name = nome
    return o.component


def copia(nome):
    c = comp(nome)
    if c.bRepBodies.count:
        print(nome, 'gia presente'); return
    c.bRepBodies.add(tm.copy(_sorgente(_des())))
    print(nome, 'copiato', c.bRepBodies.item(0).faces.count, 'facce')


def cil(r, z0, z1, x=0.0, y=0.0):
    return tm.createCylinderOrCone(adsk.core.Point3D.create(x / 10, y / 10, z0 / 10), r / 10,
                                   adsk.core.Point3D.create(x / 10, y / 10, z1 / 10), r / 10)


def anello(ri, re, z0, z1):
    a = cil(re, z0, z1)
    tm.booleanOperation(a, cil(ri, z0 - 1, z1 + 1), adsk.fusion.BooleanTypes.DifferenceBooleanType)
    return a


def scatola(x0, x1, y0, y1, z0, z1):
    ob = adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create((x0 + x1) / 20, (y0 + y1) / 20, (z0 + z1) / 20),
                                                adsk.core.Vector3D.create(1, 0, 0), adsk.core.Vector3D.create(0, 1, 0),
                                                (x1 - x0) / 10, (y1 - y0) / 10, (z1 - z0) / 10)
    return tm.createBox(ob)


def op(nome, tipo, utensile):
    c = comp(nome)
    b = c.bRepBodies.item(0)
    t = tm.copy(b)
    T = {'cut': adsk.fusion.BooleanTypes.DifferenceBooleanType, 'join': adsk.fusion.BooleanTypes.UnionBooleanType}[tipo]
    ok = tm.booleanOperation(t, utensile, T)
    if not ok or t.volume < 1e-6:
        raise RuntimeError('booleana fallita')
    nuovo = c.bRepBodies.add(t)
    b.deleteMe()
    print(nome, tipo, 'ok: vol %.3f cm3, %d facce, %d corpi' % (nuovo.volume, nuovo.faces.count, c.bRepBodies.count))


def esporta(nome, path):
    c = comp(nome)
    em = _des().exportManager
    em.execute(em.createSTEPExportOptions(path, c))
    import os
    print('STEP', path, '%.1f MB' % (os.path.getsize(path) / 1e6))


def fori_v1():
    u = None
    for ang, r in [(a, 2.25) for a in range(0, 360, 60)] + [(30, 2.0), (210, 2.0)]:
        c = cil(r, 9.0, 15.5, 27 * math.cos(math.radians(ang)), 27 * math.sin(math.radians(ang)))
        if u is None:
            u = c
        else:
            tm.booleanOperation(u, c, adsk.fusion.BooleanTypes.UnionBooleanType)
    return u


def salva_cloud():
    des = _des()
    doc = des.parentDocument
    for o in des.rootComponent.occurrences:
        if o.component.name.startswith('ruota v8'):
            o.isLightBulbOn = False
    if doc.isSaved:
        print('gia salvato:', doc.name); return
    def cerca(cart):
        for f in cart.dataFolders:
            if f.name == 'riduttore vite reversibile':
                return f
            r = cerca(f)
            if r:
                return r
    for p in app.data.dataProjects:
        f = cerca(p.rootFolder)
        if f:
            doc.saveAs('Riduttore v10 ruote', f, 'v10 22/12: anello V1 e ruota V2 in CuAl10Fe5Ni5 dalla ruota v8', '')
            print('salvato in', p.name, '/', f.name); return
    print('cartella non trovata')
