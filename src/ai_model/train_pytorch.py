import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import os
import random

class ESI_Net(nn.Module):
    def __init__(self, input_size, hidden_size, num_classes):
        super(ESI_Net, self).__init__()
        self.fc1 = nn.Linear(input_size, hidden_size)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(0.2)
        self.fc2 = nn.Linear(hidden_size, hidden_size // 2)
        self.fc3 = nn.Linear(hidden_size // 2, num_classes)
        
    def forward(self, x):
        out = self.fc1(x)
        out = self.relu(out)
        out = self.dropout(out)
        out = self.fc2(out)
        out = self.relu(out)
        out = self.fc3(out)
        return out

def load_data():
    if os.path.exists('data/dataset.csv'):
        df = pd.read_csv('data/dataset.csv')
        df = df.dropna(subset=['esi', 'age', 'triage_vital_hr', 'triage_vital_sbp', 'triage_vital_o2', 'triage_vital_temp'])
        X = df[['age', 'triage_vital_hr', 'triage_vital_sbp', 'triage_vital_o2', 'triage_vital_temp']].values
        y = (df['esi'] - 1).values
        return X, y
    else:
        np.random.seed(42)
        X, y = [], []
        for _ in range(5000):
            if random.random() < 0.2:
                esi = random.choice([0, 1])
                hr, sbp, spo2, temp = random.randint(110,160), random.randint(60,90), random.randint(80,92), 39.5
            else:
                esi = random.choice([2, 3, 4])
                hr, sbp, spo2, temp = random.randint(60,100), random.randint(110,140), random.randint(95,100), 37.0
            X.append([50, hr, sbp, spo2, temp])
            y.append(esi)
        return np.array(X, dtype=np.float32), np.array(y, dtype=np.int64)

def main():
    X, y = load_data()
    scaler = StandardScaler()
    X = scaler.fit_transform(X)
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    train_dataset = TensorDataset(torch.tensor(X_train, dtype=torch.float32), torch.tensor(y_train, dtype=torch.long))
    test_dataset = TensorDataset(torch.tensor(X_test, dtype=torch.float32), torch.tensor(y_test, dtype=torch.long))
    
    train_loader = DataLoader(train_dataset, batch_size=64, shuffle=True)
    test_loader = DataLoader(test_dataset, batch_size=64, shuffle=False)
    
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = ESI_Net(input_size=5, hidden_size=64, num_classes=5).to(device)
    
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    
    num_epochs = 15
    print(f"Đang huấn luyện mô hình PyTorch trên {device}...")
    for epoch in range(num_epochs):
        model.train()
        running_loss = 0.0
        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            running_loss += loss.item()
        
        if (epoch+1) % 5 == 0:
            print(f'Epoch [{epoch+1}/{num_epochs}], Loss: {running_loss/len(train_loader):.4f}')
            
    model.eval()
    correct = 0
    total = 0
    with torch.no_grad():
        for inputs, labels in test_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            outputs = model(inputs)
            _, predicted = torch.max(outputs.data, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()
            
    print(f'Độ chính xác của mạng trên tập Test: {100 * correct / total:.2f}%')
    
    os.makedirs('models', exist_ok=True)
    torch.save(model.state_dict(), 'models/esi_pytorch.pth')
    
    import pickle
    with open('models/scaler.pkl', 'wb') as f:
        pickle.dump(scaler, f)
        
    print("Đã lưu mô hình PyTorch và Scaler.")

if __name__ == "__main__":
    main()
