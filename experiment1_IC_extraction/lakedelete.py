from deltalake import DeltaTable

from experiment1_IC_extraction.config import CONFIG
dt = DeltaTable(CONFIG['IC_data_dir'])
partition = "data = 'IC_charge_totalvariation0.1'"
dt.delete(partition)
try:
    dt.vacuum(retention_hours=0, force=True)  # 保留最近7天的历史
    print("VACUUM 完成")
except Exception as e:
    print(f"VACUUM 失败: {e}")