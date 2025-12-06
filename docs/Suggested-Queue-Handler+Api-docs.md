

# ✅ **Best Setup for Your Pipeline (Cheap + Simple + Reliable)**

## **1. Keep using EC2 local storage for intermediates**

This is totally fine because:

* Intermediates are short-lived
* You delete them right after the pipeline
* You don’t need durable storage or backups
* You don’t want the cost & latency of S3 unless needed

Using EC2’s **instance storage / EBS** is perfect.

**Important:** Choose an EC2 instance with at least 20–40GB of EBS volume so your chunking process never runs out of space.

---

# ✅ **2. Use FastAPI + Background Worker Pattern (No Celery needed unless scaling)**

Since your job count is probably low (not thousands per hour), use:

### **FastAPI + a simple in-app background queue**

Options:

* **FastAPI BackgroundTasks** (very simple, good if only 1–2 jobs at a time)
* **A custom Python thread/queue worker**
* **Celery (only if heavy concurrency needed)**

For cost-effectiveness, I recommend:

### **🔹 FastAPI + a Python thread worker for async job execution**

This lets you:

* Accept the request instantly
* Run the 10-minute PDF summarizer asynchronously
* Not block the API server
* Use **zero extra services** → lowest cost

---

# ✅ **3. Use Supervisor (or systemd) to run everything properly on EC2**

On EC2:

* Run your FastAPI app with **Uvicorn/Gunicorn**
* Keep your worker running automatically using `supervisord` or `systemd`

This gives EC2 reliability without needing Kubernetes, ECS, Lambda, Batch, etc.

---

# ✅ **4. Instance Type Recommendation (Cheapest for your workload)**

Your pipeline uses:

* Python
* PDF splitting
* LLM calls

This is mostly **CPU-bound + network**.

### **Best budget option:**

### 👉 **t3.medium** (or **t3.large** if PDFs > 100 pages)

* 2 vCPU / 4GB RAM
* Burstable compute
* Ultra low cost
* Works great for job-based workloads

If you want even cheaper:

### 👉 **t3a.medium** (AMD, even cheaper)

You don’t need GPU since summaries use external LLM APIs.

---

# 🚫 What you *don’t* need (since your final storage is Firebase)

You **do not** need:
❌ S3
❌ Redis
❌ Celery workers
❌ Kubernetes / ECS / App Runner
❌ Load balancers (unless traffic increases)
❌ EFS

This saves you a ton of cost.

---

# 🔥 Your final architecture (optimized for your exact workflow)

```
Client → FastAPI API
           |
           | handles upload + validation
           ↓
EC2 local storage (temp)
run pipeline → chunk → summaries → build final outputs
delete temp files
           |
           ↓
Firebase (final JSON/MD/PDF)
```

* EC2 storage is temporary and cheap
* Firebase holds final outputs
* FastAPI runs the API
* Background thread/fork processes long jobs
* No extra AWS services = minimal cost

---

# 🧩 Recommended Tools (simple + cost-effective)

| Problem                       | Tool                                           |
| ----------------------------- | ---------------------------------------------- |
| Create APIs                   | **FastAPI**                                    |
| Production server             | Uvicorn                        |
| Background jobs               | **FastAPI BackgroundTask** or Python threading |
| Local temp storage cleanup    | Python `tempfile` or manual folder cleanup     | (Already Implemented.)
| Run processes reliably on EC2 | `supervisord` or `systemd`                     |
| Deployment                    | Docker                     |

---

