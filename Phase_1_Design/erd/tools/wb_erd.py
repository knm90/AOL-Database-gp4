# Runs inside MySQL Workbench: SQL script -> model -> laid-out EER diagram -> .mwb + .png
# Usage: MySQLWorkbench.exe --run-script Phase_1_Design/erd/tools/wb_erd.py   (close Workbench once kodes_erd.png appears)
import grt, mforms
ERD = "C:/Users/MSI Kevin/Desktop/Project/AOL Database/Kodes_Retail/Phase_1_Design/erd/"
log = open(ERD + "tools/wb_log.txt", "w")
POS = {"customer": (40, 40), "invoice": (360, 40), "invoice_line": (720, 40),
       "product": (1080, 40), "country": (200, 330)}

def export():
    # the diagram canvas must be realized before exportPNG renders anything
    try:
        log.write("png: %r\n" % grt.modules.Workbench.exportPNG(ERD + "kodes_erd.png"))
    except Exception:
        import traceback; log.write(traceback.format_exc())
    log.close()
    return False

try:
    grt.modules.Workbench.newDocument()
    model = grt.root.wb.doc.physicalModels[0]
    catalog = model.catalog
    schema = catalog.schemata[0]
    schema.name = "kodes_retail"
    sql = "USE kodes_retail;\n" + open(ERD + "kodes_model.sql").read()
    log.write("parse: %r\n" % grt.modules.MysqlSqlFacade.parseSqlScriptString(catalog, sql))
    log.write("newDiagram: %r\n" % grt.modules.Workbench.newDiagram(model))
    d = model.diagrams[-1]
    d.name = "KoDes Retail ERD"
    for t in schema.tables:
        d.placeTable(t, *POS[t.name])
    for t in schema.tables:
        d.createConnectionsForTable(t)
    for f in d.figures:
        f.color = "#98BFDA"
        f.manualSizing = 1
        f.width = 260
    log.write("figures: %d conns: %d\n" % (len(d.figures), len(d.connections)))
    log.write("save: %r\n" % grt.modules.Workbench.saveModelAs(ERD + "kodes_erd.mwb"))
    log.flush()
    mforms.Utilities.add_timeout(5, export)
except Exception:
    import traceback
    log.write(traceback.format_exc())
    log.close()
