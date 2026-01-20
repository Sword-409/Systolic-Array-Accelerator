import torch
import torchvision
from torchvision import datasets, transforms
import os
import shutil

# ==========================================
# 1. Configuration
# ==========================================

LOCAL_DATA_PATH = './demo_data'

OUT_DIR = "./sim_data"       # Output directory for Hex files
IMG_HEIGHT = 4               # Resize to 4x4 (for hardware demo)
IMG_WIDTH = 4
DATA_WIDTH = 8               # 8-bit Quantization
BATCH_SIZE = 10              # Use 10 images for testing

if not os.path.exists(LOCAL_DATA_PATH):
    print(f"   Error: Path not found: {LOCAL_DATA_PATH}")
    print("Please update 'LOCAL_DATA_PATH' in the script to point to your data folder.")
    exit()

if not os.path.exists(OUT_DIR):
    os.makedirs(OUT_DIR)

torch.manual_seed(42)

# ==========================================
# 2. Preprocessing Pipeline
# ==========================================

transform = transforms.Compose([
    # Convert to grayscale.
    transforms.Grayscale(num_output_channels=1),

    # Downsample original images to 4x4
    transforms.Resize((IMG_HEIGHT, IMG_WIDTH)),

    # Converts pixels from 0-255 (int) to 0.0-1.0 (float) for calculation.
    transforms.ToTensor(),
])

# ==========================================
# 3. Load Local Data
# ==========================================

print(f"Loading data from {LOCAL_DATA_PATH}...")

try:
    dataset = datasets.ImageFolder(root=LOCAL_DATA_PATH, transform=transform)
    dataloader = torch.utils.data.DataLoader(
        dataset, batch_size=BATCH_SIZE, shuffle=True)
    images, labels = next(iter(dataloader))

    print(f"   Successfully loaded {len(images)} images.")
    print(f"   Image Shape: {images.shape} (Batch, Channel, Height, Width)")
    print(f"   Labels: {labels.tolist()}")

except Exception as e:
    print("   Failed to load data. Please check directory structure.")
    print("   Structure should be: root/0/xx.png, root/1/xx.png ...")
    print(f"   Error Details: {e}")
    exit()

# ==========================================
# 4. Quantization (Float -> Int8)
# ==========================================


def quantize(tensor, width):
    # Map 0.0~1.0 to integer range (0~255 for 8-bit)
    scale = (2**width) - 1
    return torch.round(tensor * scale).int()


print(f"Quantizing to {DATA_WIDTH}-bit...")

# Flatten: [10, 1, 4, 4] -> [10, 16]
# Each row represents one complete input image/vector
flat_images = images.view(BATCH_SIZE, -1)
q_images = quantize(flat_images, DATA_WIDTH)

# ==========================================
# 5. Generate Random Weights
# ==========================================

print("Generating 4x4 random weight matrix...")
weights = torch.randint(0, 10, (4, 4))

# ==========================================
# 6. Compute Golden Results (Python Reference)
# ==========================================

print("Computing Python Golden Output...")
golden_results = []

for i in range(BATCH_SIZE):
    # Reshape flattened image back to 4x4 matrix
    img_matrix = q_images[i].view(4, 4)

    # Convert to float for calculation, then back to int
    res = torch.matmul(img_matrix.float(), weights.float())
    golden_results.append(res.int())

# ==========================================
# 7. Export Hex Files
# ==========================================


def to_hex(val, width):
    val = int(val)
    if val < 0:
        val = (1 << width) + val
    return f"{val:0{width // 4}x}"


print(f"Exporting files to {OUT_DIR} ...")

# 7.1 Export Inputs (inputs.hex)
with open(f"{OUT_DIR}/inputs.hex", "w") as f:
    for i in range(BATCH_SIZE):
        # Join 16 pixel values into one long hex string
        hex_str = "".join([to_hex(x, DATA_WIDTH)
                          for x in q_images[i].tolist()])
        f.write(hex_str + "\n")

# 7.2 Export Weights (weights.hex)
with open(f"{OUT_DIR}/weights.hex", "w") as f:
    # Flatten weights and write
    w_flat = weights.flatten().tolist()
    hex_str = "".join([to_hex(x, DATA_WIDTH) for x in w_flat])
    f.write(hex_str + "\n")

# 7.3 Export Golden Results (golden_results.txt)
# Saved as readable text for debugging
with open(f"{OUT_DIR}/golden_results.txt", "w") as f:
    for i in range(BATCH_SIZE):
        res_list = golden_results[i].flatten().tolist()
        f.write(str(res_list) + "\n")

print("All done!")
