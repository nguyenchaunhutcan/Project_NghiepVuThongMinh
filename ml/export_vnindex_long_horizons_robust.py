"""Use shared ONNX converters for a separate fixed-family release candidate."""
import json
import shutil
import onnx
from onnx import helper
import export_vnindex_long_horizons_v2 as exporter
from train_vnindex_long_horizons_v2 import ROOT,prepare,write,sha


def main():
    folder=ROOT/'reports/long_horizon_robust_20261111'
    bundle=ROOT/'deployment/vnindex_multihorizon_robust_20261111'
    assert json.loads((folder/'verification.json').read_text())['status']=='PASS'
    exporter.OUT=folder
    exporter.BUNDLE=bundle
    base,close,_,_=prepare()
    for horizon in [60,120]:
        exporter.export_final(horizon,base,close)
        directory=folder/f'T{horizon}'
        # Metadata only: graph computation was parity-verified above.
        graph=onnx.load(directory/'model.onnx')
        props={p.key:p.value for p in graph.metadata_props};props['recipe']='fixed_equal_six_families_v1'
        helper.set_model_props(graph,props);onnx.save(graph,directory/'model.onnx')
        checksum=sha(directory/'model.onnx')
        contract=json.loads((directory/'contract.json').read_text());contract.update(recipe_id='fixed_equal_six_families_v1',model_sha256=checksum,model_size_bytes=(directory/'model.onnx').stat().st_size)
        write(directory/'contract.json',contract)
        receipt=json.loads((directory/'onnx_verification.json').read_text());receipt.update(model_sha256=checksum,metadata_only_recipe_name_updated_after_parity=True)
        write(directory/'onnx_verification.json',receipt)
    bundle.mkdir(parents=True,exist_ok=True)
    shutil.copy2(folder/'verification.json',bundle/'training_verification.json')
    shutil.copy2(ROOT/'reports/long_horizon_v2_20261111/environment.json',bundle/'training_environment.json')
    write(bundle/'family_weights.json',{str(h):json.loads((folder/f'T{h}'/'family_weights.json').read_text()) for h in [60,120]})
    exporter.assemble(base,close)


if __name__=='__main__':
    main()
