from app.services.ai_detection_service import _get_session, MODEL_PATH

session = _get_session()

print("\n===== MODEL DETAILS =====")
print("Model:", MODEL_PATH)
print("Inputs:")

for item in session.get_inputs():
    print("Name:", item.name)
    print("Shape:", item.shape)
    print("Type:", item.type)

print("\nOutputs:")

for item in session.get_outputs():
    print("Name:", item.name)
    print("Shape:", item.shape)
    print("Type:", item.type)

print("\n===== MODEL METADATA =====")

metadata = session.get_modelmeta()

print("Description:", metadata.description)
print("Producer:", metadata.producer_name)
print("Version:", metadata.version)
print("Custom metadata:", metadata.custom_metadata_map)
