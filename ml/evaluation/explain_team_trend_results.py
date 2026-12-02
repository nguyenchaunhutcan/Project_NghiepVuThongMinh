"""Reproduce readable tables, uncertainty checks and figures from completed runs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix


DATA_NAMES={'D0':'Chỉ VNINDEX','D1':'VNINDEX + VN30 + VN100',
            'D2':'Ba chỉ số + 119 cổ phiếu và vốn hóa'}
MODEL_NAMES={'decision_tree':'Cây quyết định','random_forest':'Random Forest',
             'lightgbm':'LightGBM','xgboost':'XGBoost','logistic':'Logistic Regression',
             'svm_linear':'SVM linear','svm_rbf':'SVM RBF','svm_poly':'SVM polynomial',
             'svm_sigmoid':'SVM sigmoid','mlp':'MLP','gru':'GRU','lstm':'LSTM',
             'ma_rule':'Quy tắc MA20/MA50','majority':'Đoán lớp đông nhất'}


def explain_macro(truth,prediction):
    counts=np.bincount(3*truth+prediction,minlength=9).reshape(3,3)
    numerator=2*np.diag(counts)
    denominator=counts.sum(axis=0)+counts.sum(axis=1)
    return np.divide(numerator,denominator,out=np.zeros(3,dtype=float),where=denominator>0).mean()


def explain_predictions(campaign,feature_set,model):
    parts=[]
    for year in range(2022,2027):
        part=pd.read_csv(campaign/f'runs/{feature_set}_{model}_{year}/predictions_seed42.csv')
        part['year']=year
        parts.append(part)
    return pd.concat(parts,ignore_index=True)


def explain_bootstrap(reference,challenger,block,repeats=2000):
    """Paired blocks within each year; equal-year mean Macro-F1, one fixed seed."""
    assert reference.Date.tolist()==challenger.Date.tolist()
    rng=np.random.default_rng(20261106+block)
    prepared=[]
    for year in range(2022,2027):
        a=reference[reference.year==year]
        b=challenger[challenger.year==year]
        assert a.y_true.tolist()==b.y_true.tolist()
        prepared.append((a.y_true.to_numpy(int),a.y_pred.to_numpy(int),b.y_pred.to_numpy(int)))
    differences=[]
    for _ in range(repeats):
        means=[]
        for truth,left,right in prepared:
            n=len(truth)
            starts=rng.integers(0,n-block+1,size=int(np.ceil(n/block)))
            indices=(starts[:,None]+np.arange(block)).ravel()[:n]
            means.append(explain_macro(truth[indices],left[indices])-explain_macro(truth[indices],right[indices]))
        differences.append(np.mean(means))
    point=np.mean([explain_macro(y,a)-explain_macro(y,b) for y,a,b in prepared])
    low,high=np.quantile(differences,[.025,.975])
    return dict(block_sessions=block,repeats=repeats,seed=42,
                difference_mean_year_macro_f1=float(point),ci95_low=float(low),ci95_high=float(high),
                excludes_zero=bool(low>0 or high<0),
                limits='exploratory, fixed seed, within-year moving blocks; not corrected for model selection/multiple comparisons')


def explain_tables(campaign,out):
    metrics=pd.read_csv(campaign/'metrics.csv')
    assert len(metrics)==450
    summary=pd.read_csv(campaign/'summary.csv')
    assert len(summary)==42 and summary.folds.eq(5).all()
    numeric=['macro_f1','balanced_accuracy','bear_precision','bear_recall','accuracy',
             'inference_ms_per_sample','fit_and_predict_seconds','model_bytes']
    fold=metrics.groupby(['feature_set','model','fold'],as_index=False)[numeric].mean()
    means=fold.groupby(['feature_set','model'])[numeric].mean().reset_index()
    means['dataset_description']=means.feature_set.map(DATA_NAMES)
    means['model_description']=means.model.map(MODEL_NAMES)
    means.to_csv(out/'readable_metrics.csv',index=False)
    fold.to_csv(out/'yearly_metrics.csv',index=False)
    ranking=means.sort_values('macro_f1',ascending=False)
    ranking.to_csv(out/'ranking.csv',index=False)
    reference=explain_predictions(campaign,'D2','lightgbm')
    counts=confusion_matrix(reference.y_true,reference.y_pred,labels=[0,1,2])
    report=classification_report(reference.y_true,reference.y_pred,labels=[0,1,2],output_dict=True,zero_division=0)
    comparisons={}
    for ds,model in [('D1','xgboost'),('D0','random_forest'),('D0','majority'),('D0','ma_rule')]:
        comparisons[f'{ds}_{model}']=[explain_bootstrap(reference,explain_predictions(campaign,ds,model),block)
                                      for block in [20,60]]
    artifact=joblib.load(campaign/'final_refits/D2_lightgbm_seed42/model.joblib')
    names=artifact['feature_names']+['missing_'+n for n in artifact['feature_names']]
    gain=artifact['estimator'].booster_.feature_importance(importance_type='gain')
    importance=pd.DataFrame(dict(feature=names,gain=gain))
    importance['gain_share']=importance.gain/importance.gain.sum()
    importance.sort_values('gain',ascending=False).to_csv(out/'final_model_gain_importance.csv',index=False)
    value=dict(leader_descriptive=ranking.iloc[0].to_dict(),sample_count_seed42=len(reference),
               confusion_matrix_seed42=counts.tolist(),pooled_classification_report_seed42=report,
               uncertainty_comparisons=comparisons,
               aggregation='average seeds within each year, then equally average five yearly metrics',
               audit=json.loads((campaign/'VERIFICATION.json').read_text()),
               final_config=json.loads((campaign/'final_refits/D2_lightgbm_seed42/receipt.json').read_text()))
    (out/'analysis.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    return summary,fold,counts,value


def explain_figures(summary,fold,counts,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    grid=summary.pivot(index='model',columns='feature_set',values='mean_macro_f1')
    grid=grid.reindex(grid.max(axis=1).sort_values(ascending=False).index)
    fig,ax=plt.subplots(figsize=(10,8))
    chart=ax.imshow(grid.to_numpy(),vmin=0,vmax=1,cmap='YlGnBu',aspect='auto')
    ax.set_xticks(range(3),['Chỉ VNINDEX','Thêm VN30/VN100','Thêm cổ phiếu/vốn hóa'])
    ax.set_yticks(range(len(grid)),[MODEL_NAMES[n] for n in grid.index])
    for i in range(len(grid)):
        for j in range(3):ax.text(j,i,f'{grid.iloc[i,j]:.3f}',ha='center',va='center',fontsize=10)
    ax.set_title('Macro-F1 trung bình 5 năm: cao hơn là tốt hơn\nĐánh giá hồi cứu, train mở rộng từ 2006')
    fig.colorbar(chart,ax=ax,label='Macro-F1 (0–1)');fig.tight_layout()
    fig.savefig(out/'comparison_plain.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5))
    for ds,model in [('D2','lightgbm'),('D1','xgboost'),('D0','random_forest'),('D0','majority')]:
        part=fold[(fold.feature_set==ds)&(fold.model==model)]
        ax.plot(part.fold,part.macro_f1,marker='o',label=MODEL_NAMES[model]+' — '+DATA_NAMES[ds])
    ax.set_xticks(range(2022,2027));ax.set_ylim(0,1);ax.set_ylabel('Macro-F1');ax.set_xlabel('Năm đánh giá')
    ax.set_title('Chất lượng thay đổi theo năm; 2026 chỉ đến 30/09');ax.legend(fontsize=8)
    ax.grid(alpha=.25);fig.tight_layout();fig.savefig(out/'yearly_comparison.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,5))
    ax.imshow(counts,cmap='Blues')
    labels=['Giảm','Đi ngang','Tăng']
    ax.set_xticks(range(3),labels);ax.set_yticks(range(3),labels)
    for i in range(3):
        for j in range(3):ax.text(j,i,str(counts[i,j]),ha='center',va='center',color='white' if counts[i,j]>300 else 'black')
    ax.set_xlabel('Model dự đoán');ax.set_ylabel('Nhãn thực tế')
    ax.set_title('LightGBM + nhóm cổ phiếu/vốn hóa\nGộp 1.179 phiên đánh giá, seed 42')
    fig.tight_layout();fig.savefig(out/'confusion_plain.png',dpi=180);plt.close(fig)


def explain_main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign',type=Path,required=True)
    args=parser.parse_args()
    out=args.campaign/'plain_analysis';out.mkdir(exist_ok=True)
    summary,fold,counts,value=explain_tables(args.campaign,out)
    explain_figures(summary,fold,counts,out)
    print(json.dumps({k:value[k] for k in ['leader_descriptive','uncertainty_comparisons']},indent=2,ensure_ascii=False))


if __name__=='__main__':explain_main()
