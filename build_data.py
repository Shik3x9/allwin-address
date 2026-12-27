# Собирает сжатую базу меток для страницы: на каждый адрес 6 байт SHA-256, рядом список групп (категория, имя, сколько адресов).
# Источник: github.com/prettydeath/wallet-attribution (внутри OFAC SDN, DefiLlama, GraphSense, eth-labels и др.)
import time,csv,gzip,hashlib,io,json,re,sys,os,urllib.request,base64,datetime
BASE="https://raw.githubusercontent.com/prettydeath/wallet-attribution/main/data/"; LOC=sys.argv[1] if len(sys.argv)>1 else ""
NETS={"tron":["tron.csv"],"evm":["ethereum.csv","bsc.csv","arbitrum.csv","polygon.csv","base.csv","optimism.csv"],"bitcoin":["bitcoin.csv.gz"],"ton":["ton.csv"],"solana":["solana.csv"]}
RISK={"sanctioned","terrorism","ransomware","hack","scam","darknet","extremism","frozen","mixer"}
CAN=[("HTX",r"\bhtx\b|huobi"),("KuCoin",r"kucoin"),("MEXC",r"\bmexc"),("EXMO",r"\bexmo\b"),("Binance",r"^binance"),("Bybit",r"^bybit"),("OKX",r"^okx|^okex"),("Gate",r"^gate"),("Bitget",r"^bitget"),("BingX",r"^bingx"),("Kraken",r"^kraken"),("Coinbase",r"^coinbase"),("Bitfinex",r"^bitfinex"),("Garantex",r"garantex"),("Bitzlato",r"bitzlato"),("Nobitex",r"nobitex"),("Payeer",r"payeer"),("Hydra",r"^hydra")]
def rows(f):
    if LOC and os.path.exists(LOC+"/"+f): b=open(LOC+"/"+f,"rb").read()
    else:
        for k in range(6):
            try: b=urllib.request.urlopen(urllib.request.Request(BASE+f,headers={"User-Agent":"allwin-address"}),timeout=120).read(); break
            except Exception as e:
                if k==5: raise
                print("повтор",f,e); time.sleep(10*(k+1))
    if f.endswith(".gz"): b=gzip.decompress(b)
    return csv.DictReader(io.StringIO(b.decode("utf8")))
def name(r):
    l,e=r["label"],r["entity"]
    n=l.split(" Dep")[0] if re.search(r" Dep: ",l) else e
    for c,p in CAN:
        if re.search(p,n,re.I) or (c in("HTX","KuCoin","MEXC","EXMO","Garantex") and re.search(p,l,re.I)): return c
    return re.sub(r"\s*\(.*?\)","",n).strip()[:40]
def norm(net,a):
    if net=="evm": return a.lower() if re.fullmatch(r"0x[0-9a-fA-F]{40}",a) else None
    if net=="ton":
        if re.fullmatch(r"-?\d:[0-9a-fA-F]{64}",a): return a.lower()
        try: b=base64.urlsafe_b64decode(a.replace("+","-").replace("/","_")+"=="); return f"{b[1] if b[1]<128 else b[1]-256}:{b[2:34].hex()}" if len(b)==36 else None
        except Exception: return None
    return a.lower() if net=="bitcoin" and a.lower().startswith("bc1") else a
os.makedirs("data",exist_ok=True); meta={"built":datetime.date.today().isoformat(),"nets":{}}
ORDER=["sanctioned","terrorism","ransomware","hack","darknet","scam","extremism","frozen","mixer","exchange"]
for net,files in NETS.items():
    G={}; seen={}
    for f in files:
        for r in rows(f):
            cats=set(r["categories"].split(";")); risk=[c for c in ORDER if c in cats and c in RISK]; ex="exchange" in cats
            if not risk and not ex: continue
            a=norm(net,r["address"])
            if not a: continue
            c=risk[0] if risk else "exchange"; n=name(r)
            if c=="sanctioned": n="США, список OFAC"
            if c=="frozen" and not ex: n=""
            if c=="exchange" and net=="bitcoin" and n=="BitMEX": continue
            if a in seen and ORDER.index(seen[a][0])<=ORDER.index(c): continue
            seen[a]=(c,n if c in("exchange","sanctioned","hack","ransomware","darknet","mixer","terrorism","frozen") else "")
    for a,k in seen.items(): G.setdefault(k,[]).append(hashlib.sha256(a.encode()).digest()[:6])
    ks=sorted(G,key=lambda k:(ORDER.index(k[0]),-len(G[k]))); 
    open(f"data/{net}.bin","wb").write(b"".join(b"".join(sorted(G[k])) for k in ks))
    meta["nets"][net]=[[k[0],k[1],len(G[k])] for k in ks]
    print(net,len(seen),{c:sum(len(G[k]) for k in ks if k[0]==c) for c in ORDER if any(k[0]==c for k in ks)},{k[1]:len(G[k]) for k in ks if k[1] in("HTX","KuCoin","MEXC","EXMO","Binance","Bybit","Garantex","Nobitex","Bitzlato")})
json.dump(meta,open("data/meta.json","w",encoding="utf8"),ensure_ascii=False,separators=(",",":"))
