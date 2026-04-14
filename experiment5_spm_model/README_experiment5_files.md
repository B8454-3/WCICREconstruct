# experiment5_spm_model 文件说明

本文说明 `experiment5_spm_model/` 目录下各个 Python 文件的职责，以及它们在整个 SPM 建模流程中的位置，便于后续维护和阅读。

---

## 1. 整体流程

`experiment5_spm_model` 的主流程可以概括为：

1. 从 HPPC 原始 Excel 中读取目标协议区段
2. 对时间序列做预处理
3. 从专用 OCV Excel 中提取 OCV 协议区段并建立 OCV-SOC 曲线
4. 用工程化 SPM 进行整段仿真
5. 对可识别参数进行标定
6. 输出 CSV、HTML 图和参数结果

对应入口文件主要是：

- `run_spm_pipeline.py`：跑仿真
- `fit_spm_pipeline.py`：跑参数标定

---

## 2. 各文件作用

### `__init__.py`

**作用：**
- 作为 `experiment5_spm_model` 包的导出入口。
- 对外暴露最核心的配置、OCV 模型、SPM 参数和状态类。

**主要用途：**
- 让外部代码可以直接从包级别导入常用对象，而不用逐个深入子模块。

---

### `config.py`

**作用：**
- 存放 experiment5 的全局配置。
- 定义默认输入文件、默认工作表、输出目录、OCV 目录。
- 定义默认 SPM 参数。
- 定义“可拟合参数”和“固定参数元数据”。
- 定义协议分段相关阈值。

**这里管理的内容包括：**
- 数据路径配置
- 列名配置
- OCV 构建配置
- HPPC/OCV 协议识别阈值
- 标定参数范围的上游配置入口

**你通常会在什么情况下改它：**
- 更换电池文件
- 更换 sheet 名称
- 调整 OCV/HPPC 的分段规则
- 修改默认参数或固定参数说明

---

### `data_loader.py`

**作用：**
- 负责从 Excel 中读取原始数据和 step summary。
- 负责根据 `StatisticsByStep` 识别真实的 HPPC 区段和 OCV 区段。
- 负责把大文件读取限制在目标协议窗口内，避免把前置标准倍率容量测试混进来。

**核心内容：**

#### 1) `ExcelTimeSeriesLoader`
- 读取原始 `Channel-1_1` 时间序列表。
- 支持只读取指定列。
- 支持根据 `ProtocolWindow` 过滤原始行。

#### 2) `OCVStepLoader`
- 从 OCV 专用目录中按电池编号读取 step summary。

#### 3) `StepSummaryLoader`
- 通用 step summary 读取器。
- 用于 HPPC 或其他 workbook 的 `StatisticsByStep` 表。

#### 4) `ProtocolWindow`
- 描述协议窗口的数据结构。
- 保存起始 cycle、起始 step、保留的 step 集合、来源文件、选择策略等信息。

#### 5) `detect_hppc_protocol_window()`
- 从 HPPC 的 step summary 中识别真正用于建模的脉冲区段。
- 目的是排除文件前部的标准倍率容量测试段。

#### 6) `detect_ocv_protocol_window()`
- 从 OCV 的 step summary 中识别重复出现的 OCV 协议模板。
- 目的是排除 OCV 文件前部的准备步骤。

#### 7) `filter_time_series_by_protocol()` / `filter_step_summary_by_protocol()`
- 根据识别出来的协议窗口过滤原始时间序列或 step summary。

**这是当前 experiment5 很关键的文件。**
因为它决定了“你到底在用哪一段实验数据建模”。

---

### `preprocess.py`

**作用：**
- 把原始时间序列整理成模型可直接使用的规范格式。

**主要工作：**
- 校验必须列是否存在
- 解析时间戳
- 按时间排序
- 去重
- 计算：
  - `time_s`
  - `dt_s`
- 统一生成：
  - `current_a`
  - `voltage_v`
  - `charge_capacity_ah`
  - `discharge_capacity_ah`
  - `net_capacity_ah`
- 增加 `sample_index`

**作用定位：**
- 它是“数据清洗层”，位于 `data_loader.py` 和 `simulator.py` 之间。
- 不负责物理建模，只负责把数据变成规整输入。

---

### `ocv_model.py`

**作用：**
- 根据 OCV step summary 构建 `SOC -> OCV` 的插值模型。

**核心内容：**

#### 1) `OCVAnchorSet`
- 保存 OCV 锚点：
  - `soc`
  - `ocv_v`
  - 来源文件
  - 来源 sheet

#### 2) `OCVModel.from_ocv_step_dataframe()`
- 从过滤后的 OCV step summary 中提取近似静置点。
- 利用容量变化构建 SOC 坐标。
- 生成 OCV 锚点并创建模型。

#### 3) `OCVModel.voltage()`
- 对任意 SOC 做 OCV 插值。

**作用定位：**
- 它相当于 SPM 的“热力学开路电压子模型”。
- `spm_model.py` 在每一步都会调用它，把 SOC 转成 OCV。

---

### `spm_model.py`

**作用：**
- 定义 experiment5 的工程化 SPM 本体。

**核心内容：**

#### 1) `SPMParameters`
- 模型参数集合，包含：
  - 标称容量
  - 欧姆内阻
  - 扩散极化电阻/时间常数
  - 滞后极化电阻/时间常数
  - 库仑效率
  - 初始 SOC

#### 2) `SPMState`
- 动态状态集合，包含：
  - `soc`
  - `diffusion_voltage_v`
  - `hysteresis_voltage_v`

#### 3) `SingleParticleModel`
- 核心仿真类。
- `initialize_state()`：初始化状态。
- `step()`：给定上一步状态、电流、时间步长，推进一个时刻并输出端电压。

**物理意义上它做的事情：**
- 用电流积分更新 SOC
- 用一阶动态项模拟慢极化与快极化
- 用 OCV 减去欧姆压降和极化压降，得到端电压

**作用定位：**
- 这是整个 experiment5 的物理核心。

---

### `simulator.py`

**作用：**
- 把 `SingleParticleModel` 应用到整段时间序列上。

**核心内容：**
- `SPMSimulator` 逐行遍历预处理后的数据
- 调用 `SingleParticleModel.step()` 做时序仿真
- 把结果回填到 DataFrame 中

**新增输出列包括：**
- `sim_voltage_v`
- `sim_soc`
- `sim_ocv_v`
- `sim_diffusion_v`
- `sim_hysteresis_v`
- `voltage_residual_v`

**作用定位：**
- `spm_model.py` 管单步物理更新
- `simulator.py` 管整段序列批量执行

---

### `calibration.py`

**作用：**
- 做参数标定。
- 只允许拟合配置中声明为“可识别”的参数。

**核心内容：**

#### 1) `voltage_rmse()`
- 计算实测电压和仿真电压的 RMSE。

#### 2) `fit_identifiable_parameters()`
- 从 `config.py` 读取默认可拟合参数列表。
- 构造目标函数。
- 调用 `scipy.optimize.minimize` 进行优化。
- 返回：
  - 拟合后的参数对象
  - RMSE
  - 标定报告（包含 fitted/fixed 参数信息）

**作用定位：**
- 它是 experiment5 的“参数识别层”。
- 不负责数据读取，也不负责画图。
- 它依赖 `simulator.py` 来评估某组参数好不好。

---

### `plotting.py`

**作用：**
- 负责把仿真结果可视化并保存输出文件。

**核心内容：**

#### 1) `create_simulation_figure()`
- 生成 Plotly 图。
- 默认包含 4 个子图：
  - 电流
  - 实测/仿真电压对比
  - 仿真 SOC
  - 电压残差

#### 2) `save_simulation_outputs()`
- 保存：
  - CSV 结果表
  - HTML 交互图

**作用定位：**
- 它只关心“结果如何展示”，不参与建模和拟合。

---

### `run_spm_pipeline.py`

**作用：**
- 这是 experiment5 的“仿真入口脚本”。
- 用默认参数跑一遍完整流程，并输出结果文件。

**它做的事情依次是：**
1. 根据输入文件提取电池编号
2. 读取 HPPC 的 step summary
3. 识别 HPPC 协议窗口
4. 读取 OCV workbook 的 step summary
5. 识别 OCV 协议窗口
6. 构建 OCV 模型
7. 读取并过滤 HPPC 原始时间序列
8. 预处理
9. 仿真
10. 保存 CSV 与 HTML
11. 打印摘要 JSON

**适合什么时候用：**
- 想检查默认参数下模型表现时
- 想快速生成可视化结果时

---

### `fit_spm_pipeline.py`

**作用：**
- 这是 experiment5 的“参数标定入口脚本”。
- 在过滤后的 HPPC 与 OCV 数据上做参数拟合。

**它做的事情依次是：**
1. 识别 HPPC 协议窗口
2. 读取并过滤 HPPC 原始数据
3. 预处理
4. 识别 OCV 协议窗口
5. 构建 OCV 模型
6. 调用 `fit_identifiable_parameters()` 做标定
7. 打印参数、固定参数说明、RMSE、协议窗口等摘要信息

**适合什么时候用：**
- 想针对某个电池拟合参数时
- 想查看“哪些参数被拟合、哪些参数被固定”时

---

## 3. 文件之间的关系

可以把这些文件理解成 5 层：

### 第 1 层：配置层
- `config.py`

### 第 2 层：数据输入层
- `data_loader.py`
- `preprocess.py`

### 第 3 层：物理模型层
- `ocv_model.py`
- `spm_model.py`

### 第 4 层：执行与标定层
- `simulator.py`
- `calibration.py`

### 第 5 层：入口与输出层
- `run_spm_pipeline.py`
- `fit_spm_pipeline.py`
- `plotting.py`

---

## 4. 物理模型层的数学公式与参数说明

这一节专门对应物理模型层：

- `ocv_model.py`
- `spm_model.py`
- `simulator.py`
- `calibration.py`

这里的 `experiment5` 不是完整的电化学 DFN/P2D，也不是严格求解球坐标扩散偏微分方程的学术版 SPM，而是一个**工程化、可标定、可运行在大规模实验数据上的 lumped SPM-inspired voltage model**。

它的思想是：
- 用实验 OCV 曲线提供平衡电压
- 用容量积分描述 SOC 演化
- 用欧姆项描述瞬时压降
- 用两个一阶动态项描述快、慢极化
- 用最小化电压残差的方式标定可识别参数

---

### 4.1 论文风格的符号表

为了便于后续写技术报告或论文，这里把当前工程模型中的主要符号统一整理如下。

| 符号 | 单位 | 含义 | 代码对应 |
|---|---|---|---|
| $k$ | - | 离散时刻索引 | 时序样本索引 |
| $\Delta t_k$ | s | 第 $k$ 个时间步长 | `dt_s` |
| $I_k$ | A | 第 $k$ 个时刻电流，放电为正 | `current_a` |
| $V_k$ | V | 模型端电压 | `sim_voltage_v` |
| $V_k^{\mathrm{meas}}$ | V | 实测端电压 | `voltage_v` |
| $e_k$ | V | 电压残差 | `voltage_residual_v` |
| $z_k$ | - | 第 $k$ 个时刻 SOC | `sim_soc` / 状态变量 |
| $z_0$ | - | 初始 SOC | `initial_soc` |
| $Q_n$ | Ah | 标称/有效容量 | `nominal_capacity_ah` |
| $\eta$ | - | 库仑效率 | `coulombic_efficiency` |
| $R_0$ | $\Omega$ | 欧姆内阻 | `internal_resistance_ohm` |
| $R_d$ | $\Omega$ | 慢极化增益 | `diffusion_resistance_ohm` |
| $\tau_d$ | s | 慢极化时间常数 | `diffusion_time_constant_s` |
| $V_{d,k}$ | V | 慢极化状态电压 | `diffusion_voltage_v` |
| $R_h$ | $\Omega$ | 快极化增益 | `hysteresis_resistance_ohm` |
| $\tau_h$ | s | 快极化时间常数 | `hysteresis_time_constant_s` |
| $V_{h,k}$ | V | 快极化状态电压 | `hysteresis_voltage_v` |
| $U_{\mathrm{ocv}}(z)$ | V | OCV-SOC 函数 | `OCVModel.voltage()` |
| $z_{\min}, z_{\max}$ | - | OCV 锚点归一化上下限 | `soc_min`, `soc_max` |

---

### 4.2 方程编号版模型描述

下面把当前工程模型写成更接近论文风格的编号公式。

#### (1) 状态向量

$$
\mathbf{x}_k =
\begin{bmatrix}
z_k \\
V_{d,k} \\
V_{h,k}
\end{bmatrix}
\tag{1}
$$

#### (2) SOC 变化量

$$
\Delta z_k = \frac{I_k \Delta t_k}{3600\,Q_n}\,\eta
\tag{2}
$$

#### (3) SOC 离散更新

$$
z_{k+1} = \operatorname{clip}\left(
z_k - \frac{I_k \Delta t_k}{3600\,Q_n}\,\eta,
0,
1
\right)
\tag{3}
$$

#### (4) 慢极化衰减因子

$$
\alpha_d = \exp\left(-\frac{\Delta t_k}{\tau_d}\right)
\tag{4}
$$

#### (5) 慢极化状态更新

$$
V_{d,k+1} = \alpha_d V_{d,k} + (1-\alpha_d) R_d I_k
\tag{5}
$$

#### (6) 快极化衰减因子

$$
\alpha_h = \exp\left(-\frac{\Delta t_k}{\tau_h}\right)
\tag{6}
$$

#### (7) 快极化状态更新

$$
V_{h,k+1} = \alpha_h V_{h,k} + (1-\alpha_h) R_h I_k
\tag{7}
$$

#### (8) OCV 插值关系

$$
U_{\mathrm{ocv}}(z) = \operatorname{interp}\bigl(z;\;\{z_i, U_i\}_{i=1}^{N}\bigr)
\tag{8}
$$

#### (9) 端电压输出方程

$$
V_{k+1} = U_{\mathrm{ocv}}(z_{k+1}) - R_0 I_k - V_{d,k+1} - V_{h,k+1}
\tag{9}
$$

#### (10) 电压残差定义

$$
e_k = V_k^{\mathrm{meas}} - V_k^{\mathrm{sim}}
\tag{10}
$$

#### (11) RMSE 目标函数

$$
\operatorname{RMSE}_V =
\sqrt{\frac{1}{N}\sum_{k=1}^{N} e_k^2}
\tag{11}
$$

#### (12) 标定优化问题

$$
\theta_{\mathrm{fit}}^{\star}
= \arg\min_{\theta_{\mathrm{fit}}}
\sqrt{\frac{1}{N}\sum_{k=1}^{N}
\left(V_k^{\mathrm{meas}} - V_k^{\mathrm{sim}}(\theta_{\mathrm{fit}})\right)^2}
\tag{12}
$$

其中当前可标定参数集为：

$$
\theta_{\mathrm{fit}} = \{Q_n, R_0, R_d, \tau_d, z_0\}
\tag{13}
$$

而固定参数集为：

$$
\theta_{\mathrm{fix}} = \{R_h, \tau_h, \eta\}
\tag{14}
$$

---

### 4.3 从经典 SPM 到当前工程化模型的推导说明

这一节不是严格数学证明，而是说明当前代码版本是如何从“经典 SPM 思想”逐步化简到现在这个工程模型的。

#### 第一步：经典 SPM 的基本思想

经典 Single Particle Model 的核心是：

1. 正负极颗粒内部锂浓度满足球坐标扩散方程；
2. 电极表面浓度决定开路电位；
3. 再叠加反应动力学和欧姆项，得到端电压。

如果写成完整机理模型，通常会包含：

- 固相扩散 PDE
- Butler-Volmer 反应动力学
- 电解液电势或其简化近似
- 正负极分离参数
- 更细致的几何与材料参数

这类模型更接近“学术 SPM / SPMe / DFN”体系。

---

#### 第二步：为什么当前代码没有直接使用完整 SPM 方程

对于当前数据场景，直接使用完整机理模型会遇到几个问题：

1. **参数数量远多于当前可识别信息量**
   - 尤其是颗粒半径、固相扩散系数、交换电流密度、比表面积等，难以从现有 HPPC/OCV 数据中稳定反演。

2. **计算代价更高**
   - 当前仓库面对的是较大规模实验数据，完整 PDE 形式不利于快速批量处理。

3. **现阶段目标更偏工程重构**
   - 目前更关注电压重建、参数可识别性和后续 IC 重构接口，而不是精细复现全部电化学内部状态。

因此当前实现采取的是“保留 SPM 的状态演化思想，但把难以直接识别的机理项压缩成 lumped 动态项”。

---

#### 第三步：把固相扩散与复杂极化压缩成一阶动态项

在经典 SPM 中，扩散和极化本质上来自更高维状态；而当前工程模型把它们近似成两个一阶动态模块：

$$
V_{d,k+1} = \alpha_d V_{d,k} + (1-\alpha_d)R_d I_k
\tag{15}
$$

$$
V_{h,k+1} = \alpha_h V_{h,k} + (1-\alpha_h)R_h I_k
\tag{16}
$$

其本质含义是：

- 用 $V_d$ 近似慢扩散/浓差极化；
- 用 $V_h$ 近似更快的瞬态极化/滞后行为；
- 不再显式追踪颗粒内浓度分布，只保留“对端电压有影响的等效动态响应”。

这一步是从“机理状态很多”的 SPM，走向“少量 lumped 状态”的关键简化。

---

#### 第四步：把热力学部分交给实验 OCV 曲线

经典模型里，平衡电压通常写成正负极开路电位之差：

$$
U_{\mathrm{eq}} = U_p(\theta_p) - U_n(\theta_n)
\tag{17}
$$

而当前工程模型不再分别建模正负极，而是直接使用实验获得的整电芯 OCV 曲线：

$$
U_{\mathrm{ocv}} = U_{\mathrm{ocv}}(z)
\tag{18}
$$

也就是说：
- 把正负极各自的热力学函数折叠成一个整电芯函数；
- 这大幅减少了需要辨识的机理参数；
- 也更符合当前数据条件，因为我们手里直接有 OCV 测试数据。

---

#### 第五步：得到当前工程化端电压模型

综合上述简化后，完整输出就收敛成：

$$
V_{k+1} = U_{\mathrm{ocv}}(z_{k+1}) - R_0 I_k - V_{d,k+1} - V_{h,k+1}
\tag{19}
$$

这可以理解为：

- **热力学部分**：由实验 OCV 决定；
- **静态损耗部分**：由 $R_0 I$ 描述；
- **动态损耗部分**：由两个一阶极化状态描述；
- **SOC 演化部分**：由库仑积分给出。

因此，当前模型虽然名字上仍属于 SPM-inspired，但本质上已经是：

> 一个以 OCV + 库仑积分 + 欧姆项 + 双一阶极化网络 为核心的工程化电压模型。

---

#### 第六步：为什么这种简化对当前任务是合理的

对于当前 experiment5 的目标，这种简化有几个现实优势：

1. **可识别参数更少**
   - 更容易从 HPPC + OCV 数据中得到稳定结果。

2. **更易计算**
   - 适合长序列和大批量数据处理。

3. **结构清晰，便于后续扩展**
   - 如果以后你想进一步接近学术 SPM，可优先把慢极化项替换为更真实的扩散子模型；
   - 如果想转向 SPMe/P2D，也可以把当前版本视为工程基线模型。

4. **适合后续 IC 重构任务**
   - 因为它已经能在不规则工况数据上提供可解释的电压-SOC 动态关系。

---

### 4.4 一个适合写报告的简短模型定义

如果你后续要把 experiment5 写进报告或论文初稿，可以直接使用下面这段简短定义：

> 本工作采用一个工程化单粒子模型（SPM-inspired lumped voltage model）描述电池端电压动态。模型使用实验 OCV 曲线表征平衡电压，以库仑积分更新 SOC，以欧姆项表征瞬时压降，并以两个一阶动态状态分别近似慢极化与快极化过程。模型输出电压通过最小化实测电压与仿真电压之间的 RMSE 进行参数标定。相较于完整机理型 SPM/DFN，该模型显著减少了待识别参数数量，更适合当前 HPPC 与 OCV 数据条件下的工程标定与批量数据处理。

---

### 4.5 状态空间视角的紧凑写法

若从控制或系统辨识角度，也可以把当前模型看成如下非线性状态空间系统：

$$
\mathbf{x}_{k+1} = f(\mathbf{x}_k, I_k; \theta)
\tag{20}
$$

$$
V_k = g(\mathbf{x}_k, I_k; \theta)
\tag{21}
$$

其中：

$$
\mathbf{x}_k = [z_k, V_{d,k}, V_{h,k}]^\top
\tag{22}
$$

输入为：

$$
u_k = I_k
\tag{23}
$$

输出为：

$$
y_k = V_k
\tag{24}
$$

这有助于后续把当前模型与：

- ECM（等效电路模型）
- 灰箱系统辨识模型
- Kalman filtering / MHE / UKF
- 更高阶电池状态估计框架

联系起来。

---

### 4.6 参数分类的再总结（便于引用）

若只给出一句最简洁结论，可以写成：

- **参与标定且相对更关键的参数**：$Q_n, z_0$
- **参与标定但当前识别偏弱的参数**：$R_0, R_d, \tau_d$
- **固定工程默认参数**：$R_h, \tau_h$
- **文献/经验近似固定参数**：$\eta$
- **实验直接构建而非单参数标定**：$U_{\mathrm{ocv}}(z)$

---

## 5. 调用链路与执行顺序

模型的动态状态为：

$$
\mathbf{x}_k =
\begin{bmatrix}
z_k \\
V_{d,k} \\
V_{h,k}
\end{bmatrix}
$$

其中：

- $z_k$：时刻 $k$ 的荷电状态（SOC）
- $V_{d,k}$：慢极化（diffusion-like polarization）电压
- $V_{h,k}$：快极化（hysteresis-like / fast polarization）电压

模型参数为：

$$
\theta = \{Q_n, R_0, R_d, \tau_d, R_h, \tau_h, \eta, z_0\}
$$

其中：

- $Q_n$：标称容量，对应 `nominal_capacity_ah`
- $R_0$：欧姆内阻，对应 `internal_resistance_ohm`
- $R_d$：慢极化增益，对应 `diffusion_resistance_ohm`
- $\tau_d$：慢极化时间常数，对应 `diffusion_time_constant_s`
- $R_h$：快极化增益，对应 `hysteresis_resistance_ohm`
- $\tau_h$：快极化时间常数，对应 `hysteresis_time_constant_s`
- $\eta$：库仑效率，对应 `coulombic_efficiency`
- $z_0$：初始 SOC，对应 `initial_soc`

---

### 4.2 SOC 更新公式

在代码 `spm_model.py` 中，SOC 的离散更新公式为：

$$
\Delta z_k = \frac{I_k \Delta t_k}{3600\,Q_n}\,\eta
$$

并采用放电电流为正的约定，因此：

$$
z_{k+1} = \operatorname{clip}\left(z_k - \Delta z_k,\; 0,\; 1\right)
$$

展开写成：

$$
z_{k+1} = \operatorname{clip}\left(
z_k - \frac{I_k \Delta t_k}{3600\,Q_n}\,\eta,
0,
1
\right)
$$

其中：

- $I_k$：当前时刻电流，正值表示放电
- $\Delta t_k$：时间步长
- $Q_n$：有效容量
- $\eta$：库仑效率

**物理含义：**
- 电流积分决定 SOC 的变化速度；
- 容量越大，同样电流作用下 SOC 变化越慢；
- 库仑效率 $\eta$ 用于补偿充放电过程中的非理想效率。

---

### 4.3 慢极化动态公式

代码中慢极化项采用一阶惯性过程：

$$
\alpha_d = \exp\left(-\frac{\Delta t_k}{\tau_d}\right)
$$

$$
V_{d,k+1} = \alpha_d V_{d,k} + (1-\alpha_d) R_d I_k
$$

其中：

- $R_d$：慢极化电压对电流的增益
- $\tau_d$：慢极化恢复/衰减时间常数

**物理含义：**
- 它等效描述电芯在较慢时间尺度上的扩散/浓差极化；
- 不是严格 PDE 扩散方程，而是一个 lumped 一阶近似；
- 当 $\tau_d$ 较大时，极化衰减更慢；
- 当 $R_d$ 较大时，同样电流引起的慢极化压降更大。

---

### 4.4 快极化动态公式

快极化项也采用一阶惯性形式：

$$
\alpha_h = \exp\left(-\frac{\Delta t_k}{\tau_h}\right)
$$

$$
V_{h,k+1} = \alpha_h V_{h,k} + (1-\alpha_h) R_h I_k
$$

其中：

- $R_h$：快极化增益
- $\tau_h$：快极化时间常数

**物理含义：**
- 它用于吸收短时瞬态、快恢复、电压滞后等难以单独分辨的高频行为；
- 当前版本把它视为工程 lumped 项，而不是严格可识别的独立机理参数。

---

### 4.5 OCV 子模型公式

终端电压中的平衡电压由 OCV 模型给出：

$$
U_{\mathrm{ocv},k+1} = U_{\mathrm{ocv}}(z_{k+1})
$$

在实现中，$U_{\mathrm{ocv}}(z)$ 不是解析函数，而是由 OCV 专用实验数据构成的插值函数：

$$
U_{\mathrm{ocv}}(z) = \operatorname{interp}\bigl(z;\; \{z_i, U_i\}_{i=1}^{N}\bigr)
$$

其中锚点 $(z_i, U_i)$ 来自过滤后的 OCV step summary 中的近静置点。

代码中先利用容量构造一个归一化 SOC 坐标：

$$
q_i = Q_{\mathrm{chg},i} - Q_{\mathrm{dis},i}
$$

$$
\tilde q_i = q_i - \min_j q_j
$$

$$
z_i = z_{\max} - \frac{\tilde q_i}{\max_j \tilde q_j - \min_j \tilde q_j}
(z_{\max} - z_{\min})
$$

再把电压 $U_i$ 与 $z_i$ 组成 OCV 锚点。

**物理含义：**
- 当前 OCV 曲线不是文献公式，而是由专用 OCV 实验数据直接构建；
- 因而这里的 OCV 部分是“实验驱动”的，而不是“文献给定”的。

---

### 4.6 终端电压公式

模型端电压采用：

$$
V_{k+1} = U_{\mathrm{ocv}}(z_{k+1}) - R_0 I_k - V_{d,k+1} - V_{h,k+1}
$$

代入上面的极化项后，可以写为：

$$
V_{k+1} = U_{\mathrm{ocv}}(z_{k+1})
- R_0 I_k
- \left[\alpha_d V_{d,k} + (1-\alpha_d)R_d I_k\right]
- \left[\alpha_h V_{h,k} + (1-\alpha_h)R_h I_k\right]
$$

**物理解释：**
- 第一项：平衡开路电压
- 第二项：瞬时欧姆压降
- 第三项：慢极化压降
- 第四项：快极化压降

这就是当前 `spm_model.py` 中单步更新的核心数学结构。

---

### 4.7 标定目标函数

在 `calibration.py` 中，标定不是直接拟合单个公式系数，而是最小化整段时间序列上的电压残差 RMSE。

对每个采样点定义残差：

$$
e_k = V^{\mathrm{meas}}_k - V^{\mathrm{sim}}_k
$$

对应 RMSE 为：

$$
\operatorname{RMSE}_V = \sqrt{\frac{1}{N}\sum_{k=1}^{N} e_k^2}
$$

于是标定问题可写为：

$$
\theta_{\mathrm{fit}}^{\star}
= \arg\min_{\theta_{\mathrm{fit}}}
\sqrt{\frac{1}{N}\sum_{k=1}^{N}
\left(V^{\mathrm{meas}}_k - V^{\mathrm{sim}}_k(\theta_{\mathrm{fit}})\right)^2}
$$

其中：

$$
\theta_{\mathrm{fit}} = \{Q_n, R_0, R_d, \tau_d, z_0\}
$$

当前代码只对这 5 个参数做优化，其余参数固定。

---

### 4.8 数学公式中的参数分类：哪些被标定，强弱如何，哪些直接引用文献

下面这张表把公式中的每个主要参数与当前代码策略一一对应起来。

| 数学符号 | 代码参数名 | 出现位置 | 当前处理方式 | 标定强弱 | 依据来源 | 说明 |
|---|---|---|---|---|---|---|
| $Q_n$ | `nominal_capacity_ah` | SOC 更新公式 | **参与标定** | 中等 | 实验数据标定 | 会直接影响 SOC 演化速度，因此通常可从动态电压响应中间接识别，但会与初始 SOC、OCV 对齐耦合。 |
| $R_0$ | `internal_resistance_ohm` | 端电压公式 | **参与标定** | 中等偏弱 | 实验数据标定 | 理论上应由脉冲瞬时压降识别，但当前目标函数对整段 RMSE 敏感，若脉冲权重不足可能压到边界。 |
| $R_d$ | `diffusion_resistance_ohm` | 慢极化与端电压公式 | **参与标定** | 中等偏弱 | 实验数据标定 | 描述慢极化幅值，但会和 $\tau_d$、OCV 曲线以及初始 SOC 耦合。 |
| $\tau_d$ | `diffusion_time_constant_s` | 慢极化公式 | **参与标定** | 中等 | 实验数据标定 | 可由恢复段和慢动态过程间接识别，但依赖协议窗口和目标函数设计。 |
| $R_h$ | `hysteresis_resistance_ohm` | 快极化与端电压公式 | **固定，不参与标定** | 弱 / 当前不建议标定 | 默认工程值 | 当前代码中显式标记为 `fixed_default`，原因是它与其他动态项耦合过强。 |
| $\tau_h$ | `hysteresis_time_constant_s` | 快极化公式 | **固定，不参与标定** | 弱 / 当前不建议标定 | 默认工程值 | 当前代码中显式标记为 `fixed_default`，主要作为高频 lumped 项存在。 |
| $\eta$ | `coulombic_efficiency` | SOC 更新公式 | **固定，不参与标定** | 很弱 | **直接引用文献/经验近似** | 当前代码中显式标记为 `literature_based`，设定为接近 1 的常数。 |
| $z_0$ | `initial_soc` | 初始条件、SOC 更新、OCV 映射 | **参与标定** | 较强 | 实验数据标定 | 它会直接影响整段电压的 OCV 基线，是当前最容易被优化器利用的参数之一。 |
| $U_{\mathrm{ocv}}(z)$ | 由 `OCVModel` 构建 | OCV 子模型、端电压公式 | **不作为单独参数标定** | 强，但不是参数优化形式 | **直接来自实验 OCV 数据** | 这不是单个标量参数，而是由 OCV 测试数据生成的插值函数。 |
| $z_{\min}, z_{\max}$ | `soc_min`, `soc_max` | OCV 归一化公式 | 固定 | 中等 | 工程设定 | 是 OCV 锚点构造时的上下限，不在当前优化列表中。 |

---

### 4.9 关于“直接引用文献”的严格说明

就**当前代码实际状态**而言，能明确归为“直接引用文献/文献近似”的只有：

$$
\eta = \texttt{coulombic\_efficiency} = 0.999
$$

原因是 `config.py` 中已明确把它标记为：

- `status = literature_based`

而以下参数虽然没有参与标定，但**当前代码并没有给出具体文献出处**，因此更准确的说法是：

- `hysteresis_resistance_ohm`：固定默认值，不应写成“已有明确文献引用”，除非后续你补上文献来源
- `hysteresis_time_constant_s`：固定默认值，不应写成“已有明确文献引用”，除非后续你补上文献来源

也就是说，目前应区分三类：

1. **实验数据直接驱动/标定得到**
   - $Q_n, R_0, R_d, \tau_d, z_0$

2. **实验数据直接构造，但不是单参数优化**
   - $U_{\mathrm{ocv}}(z)$

3. **固定的工程/文献先验**
   - $\eta$：明确按文献/经验近似处理
   - $R_h, \tau_h$：当前只是工程默认值，不宜夸大为“已由文献严格给定” 

---

### 4.10 从公式角度理解当前标定强弱

若只从数学结构上看，当前最容易被识别的往往是：

$$
z_0 \quad \text{和} \quad Q_n
$$

因为它们直接影响：

$$
z_{k+1} \rightarrow U_{\mathrm{ocv}}(z_{k+1}) \rightarrow V_{k+1}
$$

也就是会整体抬高或压低电压基线。

而相对更难稳定识别的是：

$$
R_0,\; R_d,\; \tau_d
$$

因为它们主要依赖脉冲与恢复区段的局部动态特征。如果目标函数仍以整段 RMSE 为主、而没有对关键脉冲段加权，则这些参数容易：

- 与 OCV 对齐误差耦合
- 与初始 SOC 耦合
- 被优化器推向边界

这也解释了为什么当前运行结果中，某些电阻项仍可能被压到下边界。

---

## 5. 调用链路与执行顺序

这一部分从“脚本是怎么一路调用下去的”角度说明 `experiment5_spm_model` 的运行逻辑。

### 4.1 仿真链路：`run_spm_pipeline.py`

先给一个 Mermaid 流程图版本：

```mermaid
flowchart TD
    A[run_spm_pipeline.py] --> B[config.py\n读取默认配置]
    A --> C[data_loader.StepSummaryLoader\n读取 HPPC StatisticsByStep]
    C --> D[detect_hppc_protocol_window\n识别 HPPC 协议窗口]
    A --> E[data_loader.OCVStepLoader\n读取 OCV StatisticsByStep]
    E --> F[detect_ocv_protocol_window\n识别 OCV 协议窗口]
    F --> G[filter_step_summary_by_protocol\n过滤 OCV 准备步骤]
    G --> H[ocv_model.OCVModel.from_ocv_step_dataframe\n建立 OCV-SOC 插值模型]
    D --> I[data_loader.ExcelTimeSeriesLoader\n按协议窗口读取 HPPC 原始数据]
    I --> J[preprocess.TimeSeriesPreprocessor\n时间序列预处理]
    H --> K[simulator.SPMSimulator\n整段仿真]
    J --> K
    K --> L[spm_model.SingleParticleModel.step\n单步状态推进]
    L --> M[ocv_model.OCVModel.voltage\n查询当前 SOC 对应 OCV]
    K --> N[plotting.create_simulation_figure\n生成图像]
    N --> O[plotting.save_simulation_outputs\n保存 CSV / HTML]
    K --> P[输出摘要 JSON]
```

可以把仿真入口理解成下面这条链：

```text
run_spm_pipeline.py
  ├─ config.py
  ├─ data_loader.py
  │   ├─ StepSummaryLoader
  │   ├─ detect_hppc_protocol_window()
  │   ├─ OCVStepLoader
  │   ├─ detect_ocv_protocol_window()
  │   └─ ExcelTimeSeriesLoader
  ├─ preprocess.py
  │   └─ TimeSeriesPreprocessor
  ├─ ocv_model.py
  │   └─ OCVModel.from_ocv_step_dataframe()
  ├─ simulator.py
  │   └─ SPMSimulator
  │       └─ spm_model.py
  │           └─ SingleParticleModel.step()
  └─ plotting.py
      ├─ create_simulation_figure()
      └─ save_simulation_outputs()
```

### 4.2 仿真执行顺序

`run_spm_pipeline.py` 的实际执行顺序如下：

1. **读取配置**
   - 从 `config.py` 取得默认输入文件、列名、OCV 路径、协议过滤阈值、默认参数等。

2. **识别 HPPC 协议窗口**
   - `data_loader.StepSummaryLoader` 先读取 HPPC workbook 的 `StatisticsByStep`。
   - `data_loader.detect_hppc_protocol_window()` 找到真正的脉冲区段起点。

3. **识别 OCV 协议窗口**
   - `data_loader.OCVStepLoader` 读取对应电池的 OCV step summary。
   - `data_loader.detect_ocv_protocol_window()` 识别重复出现的 OCV 协议模板。
   - `data_loader.filter_step_summary_by_protocol()` 去掉前置准备步骤。

4. **建立 OCV 模型**
   - `ocv_model.OCVModel.from_ocv_step_dataframe()` 从过滤后的 OCV step summary 提取静置点并建立 `SOC -> OCV` 插值关系。

5. **加载 HPPC 原始时间序列**
   - `data_loader.ExcelTimeSeriesLoader` 按协议窗口只读取目标区段，而不是整张 `Channel-1_1`。

6. **预处理原始数据**
   - `preprocess.TimeSeriesPreprocessor` 清洗时间、生成 `time_s`、`dt_s`、`current_a`、`voltage_v` 等模型输入列。

7. **整段仿真**
   - `simulator.SPMSimulator` 按时间序列逐行推进。
   - 在每一步内部调用 `spm_model.SingleParticleModel.step()`。
   - `SingleParticleModel.step()` 内部又会调用 `ocv_model.OCVModel.voltage()` 获取当前 SOC 下的 OCV。

8. **生成输出**
   - `plotting.create_simulation_figure()` 生成 Plotly 图。
   - `plotting.save_simulation_outputs()` 保存 CSV 和 HTML。
   - 最后在 `run_spm_pipeline.py` 打印一份 JSON 摘要。

---

### 4.3 标定链路：`fit_spm_pipeline.py`

先给一个 Mermaid 流程图版本：

```mermaid
flowchart TD
    A[fit_spm_pipeline.py] --> B[config.py\n读取默认配置与可拟合参数]
    A --> C[data_loader.StepSummaryLoader\n读取 HPPC StatisticsByStep]
    C --> D[detect_hppc_protocol_window\n识别 HPPC 协议窗口]
    D --> E[data_loader.ExcelTimeSeriesLoader\n按协议窗口读取 HPPC 原始数据]
    E --> F[preprocess.TimeSeriesPreprocessor\n预处理时间序列]
    A --> G[data_loader.OCVStepLoader\n读取 OCV StatisticsByStep]
    G --> H[detect_ocv_protocol_window\n识别 OCV 协议窗口]
    H --> I[filter_step_summary_by_protocol\n过滤 OCV 准备步骤]
    I --> J[ocv_model.OCVModel.from_ocv_step_dataframe\n建立 OCV 模型]
    F --> K[calibration.fit_identifiable_parameters\n构造目标函数并优化]
    J --> K
    K --> L[simulator.SPMSimulator.transform\n对候选参数做整段仿真]
    L --> M[spm_model.SingleParticleModel.step\n单步推进]
    M --> N[ocv_model.OCVModel.voltage\n查询 OCV]
    K --> O[scipy.optimize.minimize\n迭代优化参数]
    O --> P[输出 fitted/fixed 参数与 RMSE]
```

参数标定入口的链路与仿真类似，但最后会进入优化器：

```text
fit_spm_pipeline.py
  ├─ config.py
  ├─ data_loader.py
  │   ├─ StepSummaryLoader
  │   ├─ detect_hppc_protocol_window()
  │   ├─ OCVStepLoader
  │   ├─ detect_ocv_protocol_window()
  │   ├─ filter_step_summary_by_protocol()
  │   └─ ExcelTimeSeriesLoader
  ├─ preprocess.py
  │   └─ TimeSeriesPreprocessor
  ├─ ocv_model.py
  │   └─ OCVModel.from_ocv_step_dataframe()
  └─ calibration.py
      └─ fit_identifiable_parameters()
          ├─ simulator.py
          │   └─ SPMSimulator
          └─ scipy.optimize.minimize
```

### 4.4 标定执行顺序

`fit_spm_pipeline.py` 的实际顺序如下：

1. **读取配置**
   - 从 `config.py` 获取输入文件、协议参数、默认 SPM 参数、可拟合参数列表。

2. **识别并过滤 HPPC 区段**
   - 先读 HPPC 的 step summary。
   - 再识别目标脉冲窗口。
   - 然后只读取该窗口对应的原始时间序列。

3. **预处理 HPPC 时间序列**
   - 用 `TimeSeriesPreprocessor` 转成模型可用格式。

4. **识别并过滤 OCV 区段**
   - 从专用 OCV workbook 里读 step summary。
   - 找到重复 OCV 模板。
   - 过滤掉前置准备步骤。

5. **建立 OCV 模型**
   - 用过滤后的 OCV summary 建立 OCV 插值模型。

6. **进入参数优化**
   - `calibration.fit_identifiable_parameters()` 构造目标函数。
   - 每次优化器给出一组参数时：
     - 创建一组候选参数
     - 调用 `SPMSimulator`
     - `SPMSimulator` 再调用 `SingleParticleModel.step()` 完成整段仿真
     - 计算 `voltage_residual_v`
     - 再由 `voltage_rmse()` 计算当前参数组的误差
   - `scipy.optimize.minimize` 反复迭代，直到得到当前最优参数。

7. **输出标定结果**
   - `fit_spm_pipeline.py` 输出：
     - HPPC/OCV 协议窗口
     - 拟合参数
     - 固定参数及原因
     - 全参数表
     - RMSE

---

### 4.5 一个最关键的嵌套调用关系

如果只看最核心的一条“物理+优化”主链，可以简化成：

```text
fit_spm_pipeline.py
  -> calibration.fit_identifiable_parameters()
      -> simulator.SPMSimulator.transform()
          -> spm_model.SingleParticleModel.step()
              -> ocv_model.OCVModel.voltage()
```

它表示：
- 标定脚本并不直接计算电压；
- 真正的电压计算发生在 `SingleParticleModel.step()`；
- 而 `step()` 里又依赖 OCV 模型；
- 优化器只是不断调用这条链，并比较误差大小。

---

### 4.6 各文件在链路中的角色总结

- `config.py`：提供全局参数和阈值
- `data_loader.py`：决定读哪段实验数据
- `preprocess.py`：把实验数据整理成统一输入
- `ocv_model.py`：提供 `SOC -> OCV` 映射
- `spm_model.py`：定义单步电压更新公式
- `simulator.py`：把单步公式扩展到整段时间序列
- `calibration.py`：把仿真包装成可优化的目标函数
- `plotting.py`：把仿真结果保存并可视化
- `run_spm_pipeline.py`：组织一次完整仿真
- `fit_spm_pipeline.py`：组织一次完整标定

---

## 6. 如果后续要改代码，优先看哪些文件

### 场景 1：想换输入数据或调整协议过滤
先看：
- `config.py`
- `data_loader.py`
- `run_spm_pipeline.py`
- `fit_spm_pipeline.py`

### 场景 2：想改 OCV 构建方式
先看：
- `ocv_model.py`
- `data_loader.py`

### 场景 3：想改 SPM 结构本身
先看：
- `spm_model.py`
- `simulator.py`

### 场景 4：想改标定策略
先看：
- `calibration.py`
- `config.py`

### 场景 5：想改图和输出文件
先看：
- `plotting.py`
- `run_spm_pipeline.py`

---

## 7. 一句话总结

`experiment5_spm_model` 是一个面向电池 HPPC/OCV 数据的工程化 SPM 工作流：
- `data_loader.py` 决定读哪段数据
- `preprocess.py` 决定怎么整理数据
- `ocv_model.py` 和 `spm_model.py` 决定模型本身
- `simulator.py` 和 `calibration.py` 决定如何仿真与拟合
- `run_spm_pipeline.py` 和 `fit_spm_pipeline.py` 决定如何实际运行
- `plotting.py` 负责最终结果展示
