import pandas as pd
import json


def extract_excel_to_faq(file_path, output_json):
    try:
        # 1. 读取 Excel 文件
        # sheet_name="问答题"
        # skiprows=3 表示从第4行开始读取数据
        df = pd.read_excel(file_path, sheet_name="判断题", skiprows=3, header=None)

        faq_list = []

        # 2. 遍历每一行数据
        for index, row in df.iterrows():
            # A列对应索引0 (题目)
            question = str(row[0]).strip()

            # 过滤掉无效行
            if not question or question == 'nan':
                continue

            # 3. 提取答案逻辑：直接提取 F 列 (索引为 5)
            # 问答题通常答案在固定的一列
            answer_val = row[5]

            # 检查单元格是否非空
            if pd.notna(answer_val) and str(answer_val).strip() != "":
                answer_text = str(answer_val).strip()
            else:
                # 如果没有答案内容，则跳过此题
                continue

            # 4. 构造问答对
            faq_list.append({
                "Question": question,
                "Answer": answer_text
            })

        # 5. 保存为 JSON 格式
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(faq_list, f, ensure_ascii=False, indent=4)

        print(f"提取完成！共提取 {len(faq_list)} 组问答题对。")
        print(f"结果已保存至: {output_json}")

    except Exception as e:
        print(f"处理过程中出错: {e}")


# --- 使用设置 ---

# 请确保路径正确
input_file = r"C:\Users\86135\Desktop\FAQ源数据集\技术综合题库20221210tosarah--勘正-1.xls"
# 输出文件名更新为 qa 结尾以作区分
output_file = r"C:\Users\86135\Desktop\FAQ源数据集\题库faq_data_判断.json"

if __name__ == "__main__":
    extract_excel_to_faq(input_file, output_file)