import csv,json,os,joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import precision_score,recall_score,f1_score,roc_auc_score
with open('data/synthetic.csv') as f:
 rows=list(csv.DictReader(f)); cols=[c for c in rows[0] if c!='target'];X=[[float(r[c]) for c in cols] for r in rows];y=[int(r['target']) for r in rows]
Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=.25,random_state=42,stratify=y);m=RandomForestClassifier(n_estimators=140,max_depth=8,random_state=42,class_weight='balanced');m.fit(Xtr,ytr);p=m.predict(Xte);prob=m.predict_proba(Xte)[:,1]
metrics={'precision':precision_score(yte,p),'recall':recall_score(yte,p),'f1':f1_score(yte,p),'roc_auc':roc_auc_score(yte,prob),'test_samples':len(yte)};os.makedirs('models',exist_ok=True);os.makedirs('metrics',exist_ok=True);joblib.dump({'model':m,'features':cols},'models/escalation_rf.joblib');json.dump(metrics,open('metrics/metrics.json','w'),indent=2);print(metrics)
