# 导入模板
import pandas as pd
import numpy as np
import time
from pyecharts.charts import Bar3D
from pyecharts.commons.utils import JsCode
import pyecharts.options as opts

# 1. 定义变量，记录表名
sheet_names = ['2015', '2016', '2017', '2018', '会员等级']
sheet_datas = pd.read_excel('data/sales.xlsx', sheet_name=sheet_names)
#print(type(sheet_datas))  # <class 'list'>

# 3. 获取2015表的数据
#print(sheet_datas['2015'])

# 4.遍历 ：查看数据（每个表格）的基本情况
for i in sheet_names:
    print(f'======================"+{i}+"======================')
    print(sheet_datas[i].head())
    print(f'======================"+info+"======================')
    print(sheet_datas[i].info())
    print(f'======================"+describe+"======================')
    print(sheet_datas[i].describe())

# 5.数据清洗（删除缺失数值，去掉异常值）
for i in sheet_names[:-1]:
    #sheet_names[:-1]表示取列表中除最后一个元素（会员等级表）之外的所有工作表，即 2015-2018 年的销售数据。
    # 5.1. 删除缺失值
    sheet_datas[i] = sheet_datas[i].dropna()
    #使用 dropna() 方法删除包含任何空值（NaN）的行。
    # 目的是避免因缺失会员 ID、订单金额等关键数据，影响后续 RFM 模型计算的准确性。
    # 5.2. 删除异常值(去掉订单金额小于1的数据)
    sheet_datas[i] = sheet_datas[i][sheet_datas[i]['订单金额'] > 1]
    # 筛选出订单金额大于1元的记录。
    # 这一步是为了剔除无效订单，如测试订单、退款订单或金额为0的记录，保证数据能真实反映用户消费行为。
    # 5.3. 建立新字段，用来记录每个sheet最后一笔消费时间，其实就是每年的12月31日
    sheet_datas[i]['max_year_date'] = sheet_datas[i]['提交日期'].max()
    # 新增一列max_year_date，值为该年度所有订单提交日期的最大值。
    # 这个字段是后续计算R（最近消费间隔）指标的关键，用来计算用户订单距离当年年末的天数。
    # 5.4遍历表格名列表，获取每个表格名
#调试：
# for i in sheet_names:
# 5.5查看是否有空值数据
#   print(sheet_datas[i].isnull().sum())
#   #统计空值数量，返回0；统计各列空值数量，验证缺失值是否已被全部删除。
# 5.6 查看每个表格的订单金额列表，最小值都是“1元”以上的价格
#    print(sheet_datas[i].describe())
#    #输出订单金额等字段的统计信息，确认异常值已被过滤，最小值均大于 1。

# 6 把前四年的数据拼接到一起
# sheet_datas.values()  #字典的values()方法， 用于获取字典中所有的值
# list(sheet_datas.values())    #把上述的数据转成列表形式
# list(sheet_datas.values())[0:-1]
data_merge = pd.concat(list(sheet_datas.values())[0:-1])
# 6.1 验证上述的数据，查看每年具体多少数据
data_merge['max_year_date'].value_counts()
# 6.2 给拼接后的数据，新增一列year ，表示数据的年份
data_merge['year'] = data_merge['提交日期'].dt.year
# 6.3 给拼接后的数据，新增一列，表示：提交订单的时间间隔
data_merge['date_interval'] = data_merge['max_year_date'] - data_merge['提交日期']

# 6.4 去掉date_interval列的日期单位
data_merge['date_interval'] = data_merge['date_interval'].dt.days
# 6.5 查看处理后的数据
# print(data_merge)
# print("=========================")
# print(data_merge.info())


# 7. 计算RFM的原始值
# 分组后聚合计算
# 基于year、会员ID列做分组之后，分别对date_interval、提交日期、订单金额做不同的运算

# as_index=False表述重置索引
# 7.1.根据年份、会员ID分组，计算用户最近一次购买的日期、订单总数、订单金额
rfm_gb = data_merge.groupby(['会员ID', 'year'], as_index=False).agg({
    # R 求分组后date_interval列中的最小值：计算当年该会员最后一次订单距离年末的间隔天数
    'date_interval': 'min',
    # F  订单频率，计算当年该会员一共消费多少次
    '订单号': 'count',
    # M  订单金额，计算当年该会员一共消费多少钱
    '订单金额': 'sum'

})

# 7.2 修改列名
rfm_gb.columns = ['会员ID', 'year', 'R', 'F', 'M']

# 7.3 查看聚合计算后的值
#rfm_gb.describe()  # R(最后一次购买日期)越小越好，F(订单总数)越大越好，M(订单金额)越大越好
# print(rfm_gb)

# 8.确定RFM划分区间
# 8.1 查看数据的基本分布情况
#rfm_gb.iloc[:, 2:]
# 再做.describe.().T操作，查看数据分布情况
print(rfm_gb.iloc[:, 2:].describe().T)

# 8.2自定义边界，划分3个区间，注意起始边界小于最小值
r_bins = [-1, 79, 255, 365]
f_bins = [0, 2, 5, 130]  # f数据的分布比较极端，所以划分的区间范围要小一些
m_bins = [0, 69, 1199, 206252]

# 9.RFM计算过程，RFM分箱操作
# pd.cut()函数，方便的将一列连续数据切分成类别型（即：把数据分成指定的n个区间，左开右闭）
# pt.cut()，参数1：要切分的值，参数2：要切分为几组/传入切分阈值列表，如果传入的是数值，会做等距间切分
# 参数labels:切分后，每个类别对应的取值，默认使用每组的阀值（最小，最大】来取值
# 参数include_lowermost:是否包含最小值，默认为True
# pd.cut(rfm_gb['r'],bins=3)

# 9.1查看类型，还是一个Series对象

# 9.2指定划分区间
pd.cut(rfm_gb['R'], bins=r_bins)
# 9.3具体的计算规则，labels参数，设置每个分组对应的标签
# r：recency（最近一次购买日期间隔），值越小，评分越高
#rfm_gb['r_label'] = pd.cut(rfm_gb['R'], bins=r_bins, labels=[3, 2, 1])
rfm_gb['r_label'] = pd.cut(rfm_gb['R'], bins=r_bins, labels=[i for i in range(len(r_bins)-1, 0, -1)])
# f：frequency（订单总数），值越大，评分越高
#rfm_gb['f_label'] = pd.cut(rfm_gb['F'], bins=f_bins, labels=[1, 2, 3])
rfm_gb['f_label'] = pd.cut(rfm_gb['F'], bins=f_bins, labels=[i+1 for i in range(len(f_bins)-1)])
# m：monetary（订单金额），值越大，评分越高
# rfm_gb['m_label'] = pd.cut(rfm_gb['M'], bins=m_bins, labels=[1, 2, 3])
rfm_gb['m_label'] = pd.cut(rfm_gb['M'], bins=m_bins, labels=[i+1 for i in range(len(m_bins)-1)])
# 9.4查看结果
print(rfm_gb)

# 10.计算DFM组合
# 为了方便计算，把r，f，m的标签转换为字符串类型
rfm_gb['r_label'] = rfm_gb['r_label'].astype(str)
rfm_gb['f_label'] = rfm_gb['f_label'].astype(str)
rfm_gb['m_label'] = rfm_gb['m_label'].astype(str)
# 10.1 计算rfm最终结果
rfm_gb['rfm_group'] = rfm_gb['r_label'] + rfm_gb['f_label'] + rfm_gb['m_label']
print(rfm_gb)
# 10.2 查看每年每种会员的总数
print("查看每年每种会员的总数")
print(rfm_gb.groupby(['year', 'rfm_group'])['会员ID'].count())


#11 RFM图像展示
display_data = rfm_gb.groupby(['year', 'rfm_group'],as_index=False)['会员ID'].count()
print(display_data)
display_data.columns=['year','rfm_group','number']            #对列名进行修改
display_data['rfm_group']=display_data['rfm_group'].astype(np.int32)
# print(display_data.head())

# 12. 显示图行
#12.1 颜色池
range_color = ['#313695', '#4575b4', '#74add1', '#abd9e9', '#e0f3f8',
               '#ffffbf', '#fee090', '#fdae61', '#f46d43', '#d73027',
               '#a50026']
range_max = int(display_data['number'].max())

# 使用JsCode自定义图表悬浮窗（Tooltip）的显示格式
# 功能：接收 ECharts 数据参数，提取RFM分组、年份和会员数，返回拼接后的HTML字符串
# 参数 params: ECharts回调传入的数据对象，value属性为包含[RFM分组,年份,会员数] 的数组
# 返回值: 格式化后的HTML文本字符串，用于在图表悬浮时展示详细信息
tooltip_formatter = JsCode("""
function(params) {
    return '当前RFM分组标签：' + params.value[1] + '<br/>' +
           '年份：' + params.value[0] + '<br/>' +
           '该组会员人数：' + params.value[2];
}
""")

# 使用 JsCode 自定义标签格式化函数
# 功能：仅在会员数量大于1000时显示数值标签，避免图表标签过于密集
label_formatter = JsCode("""
function(params) {
    if (params.value[2] > 1000) {
        return params.value[2];
    }
    return '';
}
""")

c=(
    Bar3D()   #  创建 3D 柱状图实例，用于展示三维数据关系。
    .add(
        " ", #图列
        #加载预处理后的display_data数据，将 DataFrame 转换为列表格式
        [d.tolist() for d in display_data.values],  # 数据
        # x轴category类型，名称，rfm_group，对应 RFM 分组标签。
        xaxis3d_opts=opts.Axis3DOpts(type_="category",name="分组名称"),
        # y轴category类型，名称，year，对应年份。
        yaxis3d_opts=opts.Axis3DOpts(type_="category",name="年份"),
        # z轴value类型，名称，number，对应会员数量。
        zaxis3d_opts=opts.Axis3DOpts(type_="value",name="会员数"),
    )
# 配置数据系列的显示样式选项
# 功能：开启数据标签显示，应用自定义格式化逻辑，并统一设置字体大小与颜色
    .set_series_opts(
        label_opts=opts.LabelOpts(
            is_show=True,
            formatter=label_formatter,
            font_size=10,
            color="#000"
        )
    )

    .set_global_opts(  # 全局设置
        visualmap_opts=opts.VisualMapOpts(max_=range_max,range_color=range_color),
        title_opts=opts.TitleOpts(title="RFM分组结果"),
tooltip_opts=opts.TooltipOpts(
            is_show=True,
            formatter=tooltip_formatter,
            background_color="rgba(50, 50, 50, 0.9)",
            border_color="rgba(50, 50, 50, 0.9)",
            border_width=0,
            textstyle_opts=opts.TextStyleOpts(color="#fff", font_size=13)
        )
    )
)
c.render()


#13 保存dataframe数据
# 13.1保存到excel
rfm_gb.to_excel('sales_rfm_scorel.xlsx',index=False)  # 不写出索引