import psutil

class ResourceMonitor:
    def check_resources(self):
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory().percent
        return f"CPU: {cpu}%, RAM: {memory}%"
    def get_resource_summary(self):
        return self.check_resources()
    def get_warning_status(self):
        out = []
        cpu, ram = psutil.cpu_percent(), psutil.virtual_memory().percent
        if cpu > 85: out.append("High CPU usage!")
        if ram > 85: out.append("High RAM usage!")
        return out
