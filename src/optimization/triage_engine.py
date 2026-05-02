class TriageEngine:
    def __init__(self, num_doctors=5, num_beds=20):
        self.num_doctors = num_doctors
        self.num_beds = num_beds
        self.waiting_queue = [] # Danh sách bệnh nhân đang đợi
        self.active_patients = [] # Danh sách bệnh nhân đang được điều trị
    
    def add_patient(self, patient_id, esi_level, arrival_time):
        """Thêm bệnh nhân vào hàng đợi."""
        self.waiting_queue.append({
            'patient_id': patient_id,
            'esi_level': esi_level, # 1 là ưu tiên cao nhất
            'arrival_time': arrival_time
        })
        self._sort_queue()
    
    def _sort_queue(self):
        """Sắp xếp hàng đợi theo ESI (ưu tiên ESI thấp), nếu bằng nhau thì ưu tiên người đến trước."""
        self.waiting_queue.sort(key=lambda x: (x['esi_level'], x['arrival_time']))
    
    def process_triage(self):
        """Mô phỏng phân luồng bệnh nhân vào phòng."""
        allocated = []
        while self.waiting_queue and len(self.active_patients) < self.num_beds:
            patient = self.waiting_queue.pop(0)
            self.active_patients.append(patient)
            allocated.append(patient['patient_id'])
            
        return allocated

    def get_status(self):
        return {
            'waiting': len(self.waiting_queue),
            'treating': len(self.active_patients),
            'available_beds': self.num_beds - len(self.active_patients)
        }

if __name__ == "__main__":
    # Test thử engine
    import time
    engine = TriageEngine(num_doctors=3, num_beds=5)
    
    engine.add_patient("PT-01", esi_level=3, arrival_time=time.time())
    engine.add_patient("PT-02", esi_level=1, arrival_time=time.time()) # Ưu tiên cao nhất
    engine.add_patient("PT-03", esi_level=2, arrival_time=time.time())
    
    print("Trạng thái ban đầu:", engine.get_status())
    
    allocated = engine.process_triage()
    print("Đã phân luồng cho bệnh nhân:", allocated)
    print("Trạng thái sau phân luồng:", engine.get_status())
