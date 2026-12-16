import csv,random,os
random.seed(42); os.makedirs('data',exist_ok=True)
cols=['severity','people_affected','incident_age_minutes','network_loss_rate','ack_latency_seconds','responder_distance_km','available_responder_count','message_conflict_count','operator_override_count','data_age_seconds','demand_surge_factor','resource_failure_count','target']
with open('data/synthetic.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(cols)
 for _ in range(1500):
  x=[random.randint(1,10),random.randint(1,30),random.uniform(0,60),random.random(),random.uniform(0,30),random.uniform(0,25),random.randint(0,4),random.randint(0,5),random.randint(0,3),random.uniform(0,300),random.uniform(0.5,3),random.randint(0,3)]
  z=.18*x[0]+.04*x[1]+1.6*x[3]+.04*x[4]+.35*x[7]+.5*x[11]+.3*x[10]-.55*x[6]+random.gauss(0,1); y=int(z>4.0);w.writerow(x+[y])
