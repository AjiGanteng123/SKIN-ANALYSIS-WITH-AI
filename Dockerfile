# Gunakan Python versi ringan
FROM python:3.9-slim

# Bikin folder kerja di dalam server
WORKDIR /app

# Install library sistem yang dibutuhkan OpenCV dan YOLO agar tidak error
RUN apt-get update && apt-get install -y libgl1-mesa-glx libglib2.0-0

# Copy file requirements dan install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy semua file kode dan model kamu ke server
COPY . .

# Beri tahu server Hugging Face untuk menjalankan FastAPI di port 7860
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]