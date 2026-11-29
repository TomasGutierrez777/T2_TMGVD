"""Genera las tablas LaTeX y los valores citados en el informe desde los CSV medidos."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def n(v, dec=0):
    return f"{v:,.{dec}f}".translate(str.maketrans({",":".",".":","}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("resultados",type=Path)
    ap.add_argument("comparacion_t1",type=Path)
    args=ap.parse_args()
    res=args.resultados
    def leer(nombre):
        return pd.read_csv(res/f"{nombre}.csv")
    def tabla(nombre,cabeceras,filas,alineacion):
        lineas = [r"\begin{tabular}{"+alineacion+"}",r"\hline"," & ".join(cabeceras)+r" \\ \hline"]
        if nombre=="minutos":
            lineas.insert(2,r" & \multicolumn{3}{c}{Días 25 y 26} & \multicolumn{3}{c}{Días 26 y 30} \\")
        lineas += [" & ".join(map(str,fila))+r" \\" for fila in filas]
        lineas += [r"\hline",r"\end{tabular}"]
        (res/f"tabla_{nombre}.tex").write_text("\n".join(lineas)+"\n",encoding="utf8")
    macros={}
    def dato(clave,valor):
        macros[clave]=str(valor)
    val=dict(leer("validaciones")[["prueba","valor"]].itertuples(index=False,name=None))
    dato("CantidadPesos",n(val["n_pesos"]))
    dato("MedianaPesos",n(val["mediana_abs"],6))
    dato("PruebaUnica",n(val["estimacion_unica"],2))
    dato("CeroCache",n(val["sin_cache"],8))
    dato("ConCache",n(val["con_cache"],8))
    m,e=f'{val["diferencia_rel"]:.2e}'.split("e")
    dato("DifValidacion",rf"{n(float(m),2)}\times 10^{{{int(e)}}}")
    dato("MezclaIdentica",n(val["control_mismo_minuto_mixto"]))
    dato("PesosEjemplo",", ".join(n(val[f"peso{j}"],6) for j in (1,2,3)))
    resumen=leer("resumen")
    tabla("error",["$T$ (s)","$k$","Media (\\%)","P95 (\\%)","DE","Teoría","Sketch (KiB)","Exacto (MiB)"],
          [(q.T,q.k,n(100*q.error_medio,1),n(100*q.p95,1),n(q.desv,3),n(q.teoria,3),
            n(q.mem_pico_KiB,0),n(q.mem_exacta_MiB,1)) for q in resumen.itertuples(index=False)],"rrrrrrrr")
    for k,palabra in ((32,"Menor"),(128,"Medio"),(512,"Mayor")):
        d=resumen[resumen.k==k]
        dato("Rango"+palabra, f"{n(100*d.error_medio.min(),1)} a {n(100*d.error_medio.max(),1)}\\%")
        dato("Desv"+palabra, f"{n(d.desv.min(),3)} a {n(d.desv.max(),3)}")
    dur=leer("duraciones")
    tabla("duracion",["Enero","Paquetes IPv4","$D$ (s)","10s","30s","60s","120s"],
          [[int(d),n(g.paquetes.iloc[0]),n(g.D_s.iloc[0],6),*g.sort_values("T").comparaciones.astype(int).tolist()] for d,g in dur.groupby("dia")],"lrrrrrr")
    bench=leer("rendimiento")
    tabla("cache",["$B$","Alcance","Paquetes","Llamadas","$\\phi_B$","Paquetes/s"],
          [(n(z.B),z.alcance,n(z.paquetes),n(z.llamadas),n(z.phi,4),n(z.pps)) for z in bench.itertuples(index=False)],"rlrrrr")
    bb=bench.set_index("B")
    dato("ReduccionCache",n(100*(1-bb.loc[65536,"phi"]),1))
    dato("VelCache",n(bb.loc[65536,"pps"]/bb.loc[256,"pps"],2))
    dias=pd.read_csv(res/"entre_dias.csv",dtype={"intervalo":str})
    dias["par"]=dias.dia_a.astype(str)+" y "+dias.dia_b.astype(str)
    tot=dias[dias.intervalo=="total"].reset_index(drop=True)
    tabla("totales",["Días","Diferencia de totales","$L$ exacto","$\\widehat L$","Error (\\%)","$r$ exacto"],
          [(z.par,n(z.dif_totales),n(z.L),n(z.L_est),n(100*z.error,2),n(z.r,5)) for z in tot.itertuples(index=False)],"lrrrrr")
    mins=dias[dias.intervalo!="total"].copy()
    mins["q"]=mins.intervalo.astype(int)
    a=mins.query("dia_a==25").set_index("q").sort_index()
    b=mins.query("dia_a==26").set_index("q").sort_index()
    filas=[]
    for q in sorted(set(a.index)|set(b.index)):
        fila=[q]
        for d in (a,b):
            if q not in d.index: fila+=["","",""]
            else:
                z=d.loc[q]
                fila += [n(z.L/1e6,3),n(z.L_est/1e6,3),n(z.L_mixta/1e6,3)]
        filas.append(fila)
    tabla("minutos",["Minuto","Exacto","Común","Distinta","Exacto","Común","Distinta"],filas,"rrrrrrr")
    datos_intra={}
    for dia in (25,26,30):
        d=pd.read_csv(res/"base"/f"exacto_{dia}_60.csv")
        r=d.L/(d.N+d.N.shift())
        datos_intra[dia]=r.median()
    tabla("normalizado",["Comparación","Pares","Mediana de $r$ exacto"],
          [(f"Minutos consecutivos, día {dia}",int(dur.query("dia==@dia and T==60").comparaciones.iloc[0]),n(datos_intra[dia],5)) for dia in (25,26,30)]
          + [(f"Minutos correspondientes, días {par}",len(g),n(g.r.median(),5)) for par,g in mins.groupby("par")],"lrr")
    dato("MinutosComunes",len(a))
    dato("ErrorSemillaComun",n(100*a.error.mean(),2))
    dato("ErrorSemillaMixta",n(100*a.error_mixto.mean(),2))
    dato("IntraVeintiseis",n(datos_intra[26],4))
    dato("EntrePrimerPar",n(a.r.median(),4))
    dato("TotalPrimerPar",n(tot.iloc[0].L))
    dato("DiferenciaPrimerPar",n(tot.iloc[0].dif_totales))
    dato("TotalSegundoPar",n(tot.iloc[1].L))
    dato("SentidoAbsoluto","menor" if tot.iloc[1].L<tot.iloc[0].L else "mayor")
    dato("SentidoRelativo","menor" if tot.iloc[1].r<tot.iloc[0].r else "mayor")
    dato("NormalPrimero",n(tot.iloc[0].r,5))
    dato("NormalSegundo",n(tot.iloc[1].r,5))
    top=leer("mayores_cambios")
    perf=leer("perfiles_ip")
    proto={1:"ICMP",6:"TCP",17:"UDP",47:"GRE",50:"ESP",41:"IPv6"}
    filas=[]
    for z in top.itertuples(index=False):
        dia=26 if z.a>=z.b else 30
        p=perf[(perf.dia==dia)&(perf.ip==z.ip)].iloc[0]
        prot=proto.get(int(p.proto),str(int(p.proto)))
        origen=destino="n/a"
        if p.sport>=0: origen=f"{int(p.sport)} ({n(100*p.n_sport/p.paquetes,1)}\\%)"
        if p.dport>=0: destino=f"{int(p.dport)} ({n(100*p.n_dport/p.paquetes,1)}\\%)"
        filas.append([r"\texttt{"+z.direccion+"}",n(z.a),n(z.b),f"{prot} ({n(100*p.n_proto/p.paquetes,1)}\\%)",origen,destino])
    tabla("ips",["IP publicada","Día 26","Día 30","Protocolo","P. origen","P. destino"],filas,"lrrlll")
    dato("AporteMayores",n(100*top.cambio_abs.sum()/tot.iloc[1].L,2))
    dato("IPPrincipal",top.iloc[0].direccion)
    dato("PrincipalAntes",n(top.iloc[0].a))
    dato("PrincipalDespues",n(top.iloc[0].b))
    pro=leer("protocolos")
    filas=[]
    for dia in (25,26,30):
        g=pro[pro.dia==dia].set_index("proto")
        total=g.paquetes.sum()
        cuentas=[int(g.paquetes.get(i,0)) for i in (6,17,1)]
        cuentas.append(total-sum(cuentas))
        filas.append([dia,*[f"{n(v/1e6,2)} ({n(100*v/total,1)}\\%)" for v in cuentas]])
    tabla("protocolos",["Día","TCP","UDP","ICMP","Otros"],filas,"lrrrr")
    p26=pro[pro.dia==26].set_index("proto").paquetes
    p30=pro[pro.dia==30].set_index("proto").paquetes
    dif=p30.subtract(p26,fill_value=0).sort_values()
    for signo,ix in (("Baja",0),("Sube",-1)):
        i=dif.index[ix]
        dato("Protocolo"+signo,proto.get(i,"IP "+str(i)))
        dato("Paquetes"+signo,n(abs(dif.iloc[ix])))
    dato("CambioVolumen",n(100*(1-p30.sum()/p26.sum()),2))
    t1=pd.read_csv(args.comparacion_t1)
    for sk,nombre in (("CMS","CMS"),("CountSketch","CS")):
        for w,est in ((256,"Inicio"),(4096,"Fin")):
            m=t1[(t1.sketch==sk)&(t1.w==w)].mediana_error_relativo.iloc[0]
            dato(nombre+est,n(100*m,2))
    formatos = [rf"\newcommand{{{chr(92)}{k}}}{{{v}}}" for k,v in macros.items()]
    (res/"valores.tex").write_text("\n".join(formatos)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
