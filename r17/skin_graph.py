"""Seam-welded anatomical capsule priors and constrained graph diffusion.
No remeshing or coordinate edits; region masks are approximate because source is fused."""
import sys,json
from pathlib import Path
import numpy as np
from scipy import sparse
out=Path(sys.argv[1]);d=np.load(out/'bind_input.npz');V=d['vertices'];F=d['faces'];mat=d['material'];names=d['names'].tolist();H=d['head'];T=d['tail'];I={n:i for i,n in enumerate(names)}
_,idx,inv=np.unique(np.rint(V*1e6).astype(np.int64),axis=0,return_index=True,return_inverse=True);P=V[idx].astype(float);f=inv[F];n=len(P)
M=np.zeros((n,6));np.add.at(M,(inv,mat),1);M/=M.sum(1,keepdims=True)
x,y,z=P.T;ax=np.abs(x)
def ramp(a,l,h):
 t=np.clip((a-l)/(h-l),0,1);return t*t*(3-2*t)
def seg(a,b):
 v=b-a;t=np.clip(((P-a)*v).sum(1)/(v@v+1e-12),0,1);return np.linalg.norm(P-(a+t[:,None]*v),axis=1)
D=np.stack([seg(h,t) for h,t in zip(H,T)],axis=1)
def ds(ns):return D[:,[I[k] for k in ns]].min(1)
arm_names=[k for k in names if any(s in k for s in ['upper_arm','forearm','hand','shoulder'])]
leg_names=[k for k in names if any(s in k for s in ['thigh','shin','foot','toe'])]
spine_names=[k for k in names if k.startswith('DEF-spine') and k not in ('DEF-spine.005','DEF-spine.006')]+[k for k in names if 'pelvis.' in k or 'breast.' in k]
arm_d=ds(arm_names);leg_d=ds(leg_names)
# Strong anchors correspond to observed anatomy, not colors alone.
head=ramp(z,.13,.27)
# lower rear locks isolated semantically; front face and crown remain rigid
hair=ramp(M[:,1],.15,.65)*ramp(z,-.36,-.22)*(1-ramp(z,.28,.44))*ramp(y,.055,.17)
hair=np.maximum(hair,.65*ramp(M[:,1],.35,.8)*ramp(ax,.24,.4)*ramp(z,-.23,-.08)*(1-ramp(z,.18,.32)))
hair=np.minimum(hair,1-head)
rem=1-head-hair
arm=ramp(ax,.17,.27)*(1-ramp(arm_d,.12,.25))*ramp(z,-.43,-.27)*(1-ramp(z,.10,.22))
# preserve cuffs / arms rather than pull them into robe; skin anchor only inside observed hand bands
hand_skin=ramp(M[:,0],.15,.65)*ramp(ax,.31,.40)*ramp(z,-.40,-.29)*(1-ramp(z,.04,.15))*(1-ramp(arm_d,.14,.27))
arm=np.maximum(arm,hand_skin);arm=rem*np.clip(arm,0,1);rem-=arm
low=ramp(-z,.27,.43);lower=rem*low;body=rem-lower
# Leg capsules anchor the two actual exposed legs and boots. Outer/back robe remains attached to secondary chains.
leg=(1-ramp(leg_d,.095,.19))*(1-ramp(ax,.18,.28))*(1-ramp(y,.10,.21))
legskin=ramp(M[:,0],.15,.7)*ramp(-z,.32,.45)*(1-ramp(ax,.15,.25))*(1-ramp(y,.08,.18))
boot=ramp(-z,.72,.87)*(1-ramp(ax,.17,.255))*(1-ramp(y,.085,.19))
leg=np.maximum.reduce([leg,legskin,boot]);leg=np.clip(leg,0,1)*lower;cloth=lower-leg
W=np.zeros((n,len(names)))
def put(g,w): W[:,I[g]]+=w
# Blend capsule distances with adaptive radial scale, preserving contiguous anatomical chain.
def distribute(group,amount,sigma):
 ids=[I[g] for g in group];dist=D[:,ids]; dd=dist-dist.min(1,keepdims=True)
 ww=np.exp(-dd**2/(2*sigma*sigma)-dd/(sigma*.75));ww/=ww.sum(1,keepdims=True);W[:,ids]+=ww*amount[:,None]
# head weight rigid; thin neck transition through DEF-spine.005
neck=head*(1-ramp(z,.20,.32))*.35
put('DEF-spine.006',head-neck);put('DEF-spine.005',neck);put('SEC-hair',hair)
distribute(spine_names,body,.045)
for side,sg in [('L',1),('R',-1)]:
 sideweight=ramp(x*sg,-.035,.035)
 distribute([g for g in arm_names if ('.'+side) in g],arm*sideweight,.037)
 distribute([g for g in leg_names if ('.'+side) in g],leg*sideweight,.040)
 back=ramp(y,.065,.23)*(1-ramp(ax,.12,.29))
 put('SEC-skirt.'+side,cloth*sideweight*(1-back))
put('SEC-backrobe',cloth*back)
W/=W.sum(1,keepdims=True)
# Constrained weighted adjacency diffusion. Strong seed values on head, exposed legs/hands and boots;
# blend uncertain borders along actual topology (not across nearby disconnected surfaces).
e=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0);e=e[e[:,0]!=e[:,1]]
u=np.r_[e[:,0],e[:,1]];v=np.r_[e[:,1],e[:,0]];length=np.linalg.norm(P[u]-P[v],axis=1);weights=1/np.maximum(length,.002)
A=sparse.csr_matrix((weights,(u,v)),shape=(n,n));tot=np.asarray(A.sum(1)).ravel();A=sparse.diags(1/np.maximum(tot,1e-12))@A
confidence=np.clip(np.maximum.reduce([ramp(z,.26,.36),hand_skin*.92,legskin*.96,boot*.98,hair*.8]),0,1)
anchor=(.12+.78*confidence)[:,None];prior=W.copy()
for _ in range(30):W=anchor*prior+(1-anchor)*(A@W)
# Rigid head/crown above neck, avoid accidental transfer across fused hair/body contacts.
rigid=ramp(z,.26,.35);W*=1-rigid[:,None];W[:,I['DEF-spine.006']]+=rigid
# Explicit exposed skin anchors (strong evidence only), exclude cloth/hair from those points.
exposed=(hand_skin>.65)|(legskin>.65)|(boot>.84)
for g in ['SEC-skirt.L','SEC-skirt.R','SEC-backrobe','SEC-hair']:W[exposed,I[g]]=0
# top four influences; keep precise normalized values, quantize for efficient Blender groups
order=np.argsort(W,axis=1);np.put_along_axis(W,order[:,:-4],0,axis=1);W/=np.maximum(W.sum(1,keepdims=True),1e-12)
Q=np.rint(W*256).astype(np.int16);Q[np.arange(n),W.argmax(1)]+=256-Q.sum(1);assert np.all(Q>=0) and np.all(Q.sum(1)==256)
np.savez_compressed(out/'weights.npz',names=np.array(names),weights=Q,inv=inv,positions=P)
clothids=[I[g] for g in ['SEC-skirt.L','SEC-skirt.R','SEC-backrobe']]
receipt={'method':'anatomical capsule seed priors + 30 constrained surface graph diffusion iterations; seam-consistent weights','welded_positions':n,'triangles':len(F),'deform_groups':len(names),'max_influences':int((Q>0).sum(1).max()),'exposed_anchor_vertices':int(exposed.sum()),'cloth_weight_on_exposed_anchors':float(Q[exposed][:,clothids].sum()/256/max(1,exposed.sum())),'head_rigid_vertices':int((rigid==1).sum()),'physical_part_separation':False,'rest_geometry_edited':False}
(out/'skin_receipt.json').write_text(json.dumps(receipt,indent=2));print(receipt)
