FROM python:3.10

WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt /app/

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project
COPY . /app

# Expose port
EXPOSE 8000

# Run the application
CMD ["uvicorn", "back_end.app:app", "--host", "0.0.0.0", "--port", "8000"]

