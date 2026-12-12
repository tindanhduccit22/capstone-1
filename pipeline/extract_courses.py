import json
import os
from sqlalchemy import create_engine, text

DATABASE_URL = os.environ["DATABASE_URL"]

def extract_courses(output_file="course_data_raw.jsonl"):
    engine = create_engine(DATABASE_URL)

    query = text("""
        SELECT
            c.course_code,
            c.course_name,
            c.credits,
            c.ielts_requirement
        FROM Course c
        ORDER BY c.course_code ASC;
    """)

    curriculum_query = text("""
        SELECT
            cc.course_code,
            cu.cohort,
            m.major_id,
            m.major_name,
            cg.group_id,
            cg.group_name,
            cg.is_elective
        FROM CurriculumCourse cc
        JOIN CurriculumGroup cg ON cc.group_id = cg.group_id
        JOIN Curriculum cu ON cg.curriculum_id = cu.curriculum_id
        JOIN Major m ON cu.major_id = m.major_id
        ORDER BY cc.course_code, cu.cohort, m.major_id, cg.group_id;
    """)

    prerequisite_query = text("""
        SELECT
            cp.course_code,
            cp.required_code,
            c.course_name AS required_name,
            cp.option_group,
            cp.kind
        FROM CoursePrerequisite cp
        JOIN Course c ON cp.required_code = c.course_code
        ORDER BY cp.course_code, cp.option_group, cp.required_code ASC;
    """)

    extracted_data = []
    with engine.connect() as conn:
        results = conn.execute(query)
        curriculum_results = conn.execute(curriculum_query)
        prerequisite_results = conn.execute(prerequisite_query)

        prerequisites = {}
        for row in prerequisite_results:
            course_code = row.course_code
            if course_code not in prerequisites:
                prerequisites[course_code] = {}

            group = row.option_group
            if group not in prerequisites[course_code]:
                prerequisites[course_code][group] = []

            prerequisite = {
                "required_code": row.required_code,
                "required_name": row.required_name,
                "kind": row.kind
            }
            prerequisites[course_code][group].append(prerequisite)



        course = {}
        for row in curriculum_results:
            course_code = row.course_code
            if course_code not in course:
                course[course_code] = {"curricula": []}

            curriculum = {
                "cohort": row.cohort,
                "major_id": row.major_id,
                "major": row.major_name,
                "group_id": row.group_id,
                "group_name": row.group_name,
                "is_elective": bool(row.is_elective)
            }
            course[course_code]["curricula"].append(curriculum)

        for row in results:
            prerequisite_groups = []

            for group, required_courses in prerequisites.get(row.course_code, {}).items():
                prerequisite_group = {
                    "option_group": group,
                    "required_courses": required_courses
                }
                prerequisite_groups.append(prerequisite_group)

            if not prerequisite_groups:
                prerequisite_text = "Không có môn học tiên quyết"
            else:
                group_texts = []
                for group in prerequisite_groups:
                    required_codes = []
                    for required_course in group["required_courses"]:
                        required_codes.append(required_course["required_code"])

                    or_text = " hoặc ".join(required_codes)
                    if len(required_codes) > 1:
                        or_text = f"({or_text})"
                    group_texts.append(or_text)
                prerequisite_text = " và ".join(group_texts)

            curricula_texts = []
            curricula = course.get(row.course_code, {}).get("curricula", [])
            for item in curricula:
                course_type = "tự chọn" if item['is_elective'] else "bắt buộc"

                description = (
                    f"Khóa {item['cohort']}, "
                    f"ngành {item['major']}: "
                    f"thuộc nhóm {item['group_name']}, "
                    f"là môn {course_type}."
                )

                curricula_texts.append(description)

            curricula_text = (
                " ".join(curricula_texts)
                if curricula_texts
                else "Chưa có thông tin chương trình đào tạo."
            )


            ielts = row.ielts_requirement if row.ielts_requirement else "không có thông tin yêu cầu IELTS"
            context_text = (
                f"Môn {row.course_name} có mã môn học là {row.course_code}. "
                f"Số tín chỉ của môn học: {row.credits}. "
                f"Điều kiện IELTS: {ielts}. "
                f"Chương trình đào tạo: {curricula_text} "
                f"Yêu cầu tiên quyết của môn học: {prerequisite_text}."
            )

            doc = {
                "doc_id": f"course:{row.course_code}",
                "context_text": context_text,
                "metadata": {
                    "doc_type": "course",
                    "course_code": row.course_code,
                    "course_name": row.course_name,
                    "credits": row.credits,
                    "curricula": course.get(row.course_code, {}).get("curricula", []),
                    "prerequisite_groups": prerequisite_groups,
                    "ielts_requirement": row.ielts_requirement
                }
            }
            extracted_data.append(doc)



    with open(output_file, 'w', encoding='utf-8') as f:
        for item in extracted_data:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')

    print(f"Đã trích xuất {len(extracted_data)} bản ghi ra {output_file}")

if __name__ == "__main__":
    extract_courses()