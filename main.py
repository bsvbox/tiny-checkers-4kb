import json,os,sys,urllib.request as r,urllib.error as E
Z=[20000];W=12;F="abcdefgh"
def I(r,f):return r*4+(f-r%2)//2 if 0<=r<8 and 0<=f<8 else-1
G=[]
for i in range(32):
 _r=i//4;f=(i%4)*2+_r%2;G.append([(a,I(_r+a,f+b),I(_r+2*a,f+2*b))for a,b in((1,1),(1,-1),(-1,1),(-1,-1))if I(_r+a,f+b)>=0])
A=(0,4,8,14,20,28,40)
K=tuple(6-int(abs(i//4-3.5)+abs((i%4)*2+(i//4)%2-3.5))for i in range(32))
T={};H=[0]*1024;N=[0]
class X(Exception):pass
U=os.environ.get("MAKEFUN_ENV_URL","")
def y(i):
 _r=i//4;return F[(i%4)*2+_r%2]+str(_r+1)
def j(b,s,i,p,C,o):
 v=b[i];m=False
 for a,t,u in G[i]:
  if v==s and a!=s:continue
  if u>=0 and b[t]*s<0 and b[u]==0:
   w=b[t];b[t]=0;b[i]=0
   k=v==s and(u//4==7 if s==1 else u//4==0)
   b[u]=2*s if k else v
   if k:o.append((tuple(p+[u]),tuple(C+[t])))
   else:j(b,s,u,p+[u],C+[t],o)
   b[t]=w;b[i]=v;b[u]=0;m=True
 if not m and len(p)>1:o.append((tuple(p),tuple(C)))
def C(b,s):
 o=[]
 for i,p in enumerate(b):
  if p*s>0:j(b,s,i,[i],[],o)
 return o
def g(b,s):
 c=C(b,s)
 if c:return c
 m=[]
 for i,p in enumerate(b):
  if p*s<=0:continue
  for a,t,u in G[i]:
   if p==s and a!=s:continue
   if b[t]==0:m.append(((i,t),()))
 return m
def v(b,s):
 for i,p in enumerate(b):
  if p*s>0:
   for a,t,u in G[i]:
    if b[t]==0 and(p!=s or a==s):return True
 return False
def d(b,m):
 p,c=m;f,t=p[0],p[-1];v=b[f];w=[(x,b[x])for x in c]
 for x,_ in w:b[x]=0
 b[f]=0;n=2 if v==1 and t//4==7 else(-2 if v==-1 and t//4==0 else v)
 b[t]=n;return(f,t,v,w)
def u(b,m,z):
 f,t,v,w=z;b[t]=0;b[f]=v
 for x,y in w:b[x]=y
def e(b,s):
 q=0
 for i,p in enumerate(b):
  if p==1:q+=100+A[i//4]+(10 if i<4 else 0)
  elif p==-1:q-=100+A[7-i//4]+(10 if i>=28 else 0)
  elif p==2:q+=300+K[i]
  elif p==-2:q-=300+K[i]
 return q*s
def o(m,b):
 def k(v):
  p,c=v;w=len(c)*1000;t=p[-1];z=b[p[0]]
  if(z==1 and t//4==7)or(z==-1 and t//4==0):w+=500
  return-(w+H[p[0]*32+t]//16)
 m.sort(key=k);return m
def z(b,s,a,B):
 N[0]+=1
 if N[0]>Z[0]:raise X
 m=C(b,s)
 if not m and not v(b,s):return-100000
 t=e(b,s)
 if t>=B:return B
 if t>a:a=t
 for x in o(m,b):
  q=d(b,x);t=-z(b,-s,-B,-a);u(b,x,q)
  if t>=B:return B
  if t>a:a=t
 return a
def S(b,s,h,a,B):
 N[0]+=1
 if N[0]>Z[0]:raise X
 if h<=0:return z(b,s,a,B)
 k=(tuple(b),s,h);n=T.get(k)
 if n is not None:
  c,f,y=n
  if f==0:return c
  if f==1 and c>=B:return B
  if f==2 and c<=a:return a
 m=g(b,s)
 if not m:return-100000-h
 m=o(m,b)
 if n is not None and y is not None and y in m:
  m.remove(y);m.insert(0,y)
 w=-1000000;y=None;A=a
 for i,x in enumerate(m):
  q=d(b,x)
  if i==0:t=-S(b,-s,h-1,-B,-A)
  else:
   t=-S(b,-s,h-1,-A-1,-A)
   if t>A:t=-S(b,-s,h-1,-B,-A)
  u(b,x,q)
  if t>w:w=t;y=x
  if t>A:
   A=t
   if A>=B:
    if not x[1]:H[x[0][0]*32+x[0][-1]]+=h*h
    break
 if len(T)>300000:T.clear()
 T[k]=(w,2 if w<=a else(1 if w>=B else 0),y)
 return w
def m(b,s):
 v=g(b,s)
 if not v:return None
 if len(v)==1:return v[0]
 v=o(v,b)
 w=v[0];n=sum(1 for p in b if p)
 Z[0]=70000 if n<=8 else(35000 if n<=15 else 20000)
 N[0]=0
 try:
  for h in range(1,W+1):
   q=[];A=-1000000
   for x in v:
    r=d(b,x);t=-S(b,-s,h-1,-1000000,-A);u(b,x,r);q.append((t,x))
    if t>A:A=t
   q.sort(key=lambda z:-z[0]);w=q[0][1];v=[x for _,x in q]
 except X:pass
 return w
def p(o):
 a=o.split();n={".":0,"b":1,"B":2,"w":-1,"W":-2}
 return[n[c]for c in a[0]],1 if a[1]=="b" else-1
def h(g):
 b,s=p(g["position"]);v=m(b,s)
 return None if v is None else"".join(y(i)for i in v[0])
def P(a,b):
 q=r.Request(U+a,data=json.dumps(b).encode(),headers={"content-type":"application/json"})
 try:
  with r.urlopen(q)as t:return json.load(t)
 except E.HTTPError as z:return{"status":"error","code":z.code}
def M():
 if not U:sys.exit(1)
 while True:
  g=P("/game",{})
  if g.get("status")=="done":break
  if g.get("status")=="error":sys.exit(1)
  while g.get("status")=="your_move":
   v=h(g);L=g.get("legal_moves",[])
   if v is None or v not in L:
    if L:v=L[0]
    else:P("/resign",{"game":g["game"]});break
   g=P("/move",{"game":g["game"],"move":v})
   if g.get("status")=="error":g=P("/game",{})
if __name__=="__main__":M()
