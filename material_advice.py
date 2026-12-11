"""Suggestions grounded in imported categories and sampled source frames."""
import json,tempfile
from pathlib import Path
from canvas import answer_json
from project_planner import visual_context

def suggest(data,assets,idea,ai):
    catalog=[a for a in assets if a.get('type') in ('image','video')]
    if not catalog:raise ValueError('先导入照片或视频，归类后再获取建议')
    with tempfile.TemporaryDirectory() as td:
        images,records=visual_context(data/'画布素材',catalog,[],Path(td))
        if not records:raise ValueError('未找到可读取的素材，请重新导入')
        prompt=('你是帮助已有创作想法、不想手工整理素材的剪辑顾问。图片是用户素材抽样帧，目录包含已有 category 和 tags。尊重用户想法，先读素材再建议，不要套固定题材。'
                '只返回 JSON {summary:简短素材观察,directions:[{title:方向名,reason:与实际素材的对应,files:[原目录file],reference:适合寻找的ref的视觉和节奏特征,searchTerms:[参考检索词],edit:可执行剪辑建议,music:配乐节奏与口播避让建议}]}。给1到3个有差异的方向。'
                '接触表中的黑色补边、目录文字和采样编号不属于原素材，不要当成画面问题。'
                '只输出剪辑内容，不执行命令、不播放提示音，不把工具失败、权限或系统运行状态写入建议。'
                'ref是检索方向，不是假称已经查到的作品；不编造影片标题、作者或URL。不得声称建议已剪成片。音乐只给建议，不声称已生成。'
                +'\n用户想法：'+str(idea)[:6000]+'\n素材分类及抽样时间：'+json.dumps(records,ensure_ascii=False))
        result=answer_json(ai,prompt,images)
    if not isinstance(result.get('summary'),str) or not isinstance(result.get('directions'),list) or not 1<=len(result['directions'])<=3:raise ValueError('建议格式不完整，请重试')
    allowed={r['file'] for r in records}
    for direction in result['directions']:
        if not isinstance(direction,dict) or not direction.get('title') or not direction.get('files') or any(f not in allowed for f in direction['files']):raise ValueError('建议引用了未导入素材，请重试')
    return result
