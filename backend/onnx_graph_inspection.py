from pathlib import Path
import onnx

path = Path("backend/models/pretrained/yolov8n.onnx")
model = onnx.load(str(path), load_external_data=False)

print("\n===== MODEL DETAILS =====")
print("IR version:", model.ir_version)
print("Producer:", model.producer_name)
print("Producer version:", model.producer_version)

print("\n===== OPSET =====")
for opset in model.opset_import:
    print("Domain:", opset.domain, "| Version:", opset.version)

print("\n===== GRAPH INPUTS =====")
for item in model.graph.input:
    print(item.name, item.type)

print("\n===== GRAPH OUTPUTS =====")
for item in model.graph.output:
    print(item.name, item.type)

print("\n===== LAST 40 OPERATORS =====")
for node in model.graph.node[-40:]:
    print(
        node.op_type,
        "| Inputs:", list(node.input),
        "| Outputs:", list(node.output)
    )

print("\n===== MODEL FILE SIZE =====")
print(path.stat().st_size, "bytes")
