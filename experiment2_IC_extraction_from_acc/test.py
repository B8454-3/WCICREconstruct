import numpy as np
capacity_right = np.arange(19.1, 15.2, -0.01).tolist()
capacity_left = [i-0.01 for i in capacity_right]
print(capacity_right)