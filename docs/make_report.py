# -*- coding: utf-8 -*-
'''生成课程项目报告 DOCX。

读取：results/eval_summary.json、results/exp_ecology.json、models/train_meta.json、results/*.png
输出：docs/ECO_WORLD项目报告.docx
'''
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / 'results'
OUT = Path(__file__).resolve().parent / 'ECO_WORLD项目报告.docx'

BODY_FONT = '宋体'
HEAD_FONT = '黑体'
WEST_FONT = 'Times New Roman'


def set_run_font(run, cn=BODY_FONT, size=12, bold=False, color=None):
    run.font.name = WEST_FONT
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    rfonts.set(qn('w:eastAsia'), cn)
    rfonts.set(qn('w:ascii'), WEST_FONT)
    rfonts.set(qn('w:hAnsi'), WEST_FONT)


def style_setup(doc):
    st = doc.styles['Normal']
    st.font.name = WEST_FONT
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), BODY_FONT)
    pf = st.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(24)

    for name, size in (('Heading 1', 16), ('Heading 2', 14), ('Heading 3', 12)):
        h = doc.styles[name]
        h.font.name = WEST_FONT
        h.font.size = Pt(size)
        h.font.bold = True
        h.font.color.rgb = RGBColor(0, 0, 0)
        rpr = h.element.get_or_add_rPr()
        rf = rpr.find(qn('w:rFonts'))
        if rf is None:
            rf = OxmlElement('w:rFonts')
            rpr.append(rf)
        rf.set(qn('w:eastAsia'), HEAD_FONT)
        rf.set(qn('w:ascii'), WEST_FONT)
        rf.set(qn('w:hAnsi'), WEST_FONT)
        h.paragraph_format.first_line_indent = Pt(0)
        h.paragraph_format.space_before = Pt(14 if size == 16 else 11)
        h.paragraph_format.space_after = Pt(6 if size == 16 else 5)
        h.paragraph_format.keep_with_next = True


def heading(doc, text, level=1, page_break=False):
    if page_break:
        doc.add_page_break()
    p = doc.add_heading(text, level=level)
    for r in p.runs:
        set_run_font(r, HEAD_FONT, {1: 16, 2: 14, 3: 12}[level], bold=True, color=(0, 0, 0))
    return p


def body(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.first_line_indent = Pt(24)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(text)
    set_run_font(r, BODY_FONT, 12)
    return p


def caption(doc, text, above=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6 if above else 4)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    set_run_font(r, BODY_FONT, 10.5)
    return p


def add_figure(doc, path, width_cm, cap):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    caption(doc, cap)


def _cell_shading(cell, color='D9D9D9'):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), color)
    tcPr.append(shd)


def _borders(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge, sz in (('top', 8), ('bottom', 8), ('insideH', 4)):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), str(sz))
        el.set(qn('w:color'), '000000')
        borders.append(el)
    for edge in ('left', 'right', 'insideV'):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'none')
        borders.append(el)
    tblPr.append(borders)


def three_line_table(doc, headers, rows, cap):
    caption(doc, cap, above=True)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(table)

    hdr = table.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement('w:tblHeader'))
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(h)
        set_run_font(r, BODY_FONT, 10.5, bold=True)
        _cell_shading(c)

    for row in rows:
        cells = table.add_row().cells
        for i, v in enumerate(row):
            p = cells[i].paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(v))
            set_run_font(r, BODY_FONT, 10.5)
    return table


def add_page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    f1 = OxmlElement('w:fldChar')
    f1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = ' PAGE '
    f2 = OxmlElement('w:fldChar')
    f2.set(qn('w:fldCharType'), 'end')
    run._r.append(f1)
    run._r.append(instr)
    run._r.append(f2)
    set_run_font(run, BODY_FONT, 10.5)


def restart_numbering(section, start=1):
    sectPr = section._sectPr
    pg = sectPr.find(qn('w:pgNumType'))
    if pg is None:
        pg = OxmlElement('w:pgNumType')
        sectPr.append(pg)
    pg.set(qn('w:start'), str(start))


def add_toc(doc):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    run = p.add_run()
    f1 = OxmlElement('w:fldChar')
    f1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = 'TOC \\o "1-2" \\h \\z \\u'
    sep = OxmlElement('w:fldChar')
    sep.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t')
    t.text = '（在 Word 中按 F9 更新目录）'
    end = OxmlElement('w:fldChar')
    end.set(qn('w:fldCharType'), 'end')
    for el in (f1, instr, sep, t, end):
        run._r.append(el)


def build():
    M = json.loads((RES / 'eval_summary.json').read_text(encoding='utf-8'))['policies']
    P = json.loads((RES / 'exp_ecology.json').read_text(encoding='utf-8'))
    v2 = json.loads((RES / 'eval_v2.json').read_text(encoding='utf-8'))['policies']['dqn']
    r_, ru, dq = M['random'], M['rule'], M['dqn']
    A, B, C = P['A_ai_effect'], P['B_predation'], P['C_climate']

    doc = Document()
    style_setup(doc)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    for side in ('top_margin', 'bottom_margin', 'left_margin', 'right_margin'):
        setattr(sec, side, Cm(2.5))

    for _ in range(4):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_run_font(p.add_run('深度学习课程期末项目报告'), HEAD_FONT, 16, bold=True)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run_font(p.add_run('ECO WORLD：基于深度强化学习的\n人工生态系统模拟与智能行为决策平台'),
                 HEAD_FONT, 22, bold=True)

    for _ in range(3):
        doc.add_paragraph()
    for label, value in (('姓　　名', '李欣茹'), ('学　　号', '0241123826'),
                         ('专　　业', '电子信息类'), ('指导教师', '＿＿＿＿＿＿'),
                         ('代码仓库', 'https://github.com/rr3848/EcoWorld'),
                         ('日　　期', '2026 年 12 月')):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        set_run_font(p.add_run(label + '：' + value), BODY_FONT, 14)

    doc.add_section(WD_SECTION.NEW_PAGE)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run_font(p.add_run('目　　录'), HEAD_FONT, 16, bold=True)
    add_toc(doc)

    sec3 = doc.add_section(WD_SECTION.NEW_PAGE)
    restart_numbering(sec3, 1)
    sec3.footer.is_linked_to_previous = False
    add_page_number_footer(sec3)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run_font(p.add_run('摘　　要'), HEAD_FONT, 14, bold=True)
    body(doc, '人工智能技术正在从“识别”走向“决策”，而强化学习是让智能体在动态环境中自主学会决策的主要途径。'
              '本文设计并实现了一个可交互的人工生态系统 ECO WORLD：在 64×44 的网格世界中，草地以连续场的方式'
              '生长并受季节调节，兔子觅食繁殖，狐狸在其视野内追捕猎物，种群规模受能量收支与密度制约共同约束。'
              '其中一只兔子由深度 Q 网络（DQN）接管，网络输入为 5×5 局部视野构成的 78 维观测，输出 8 个移动方向'
              '与停留共 9 个动作。模型仅含 27 785 个参数，在 CPU 上从零训练 3000 个回合。'
              '在 30 局、每局上限 600 tick 的评估中，DQN 策略的平均存活时间为 97.4 tick，'
              '是随机策略（39.6 tick）的 2.46 倍，但仍低于人工规则策略（147.2 tick）。'
              '生态实验显示：无捕食者时兔群稳定在 220 只的环境容纳量附近；狐狸增至 10 只时兔群被压制；'
              '增至 18 只时兔群先崩溃到 5 只，随后因捕食者饿死而回升；降水减半与加倍都会破坏系统稳定性，'
              '后者甚至导致兔群灭绝，说明“资源变多未必更好”的时滞效应。'
              '本文的贡献在于把生态规则、强化学习与可视化界面整合为一个可复现的完整系统，'
              '并对模型的失败之处作了如实分析。')
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Pt(0)
    set_run_font(p.add_run('关键词：'), HEAD_FONT, 12, bold=True)
    set_run_font(p.add_run('深度强化学习；DQN；生态系统仿真；智能行为决策；种群动态'), BODY_FONT, 12)

    # 1 引言
    heading(doc, '1　引言', 1, page_break=True)
    heading(doc, '1.1　研究背景与意义', 2)
    body(doc, '过去十年，深度学习在感知任务上取得了远超人类的成绩，但在“做决定”这件事上，'
              '真正让机器自己学会策略的仍然是强化学习。从 Atari 游戏到机器人控制，强化学习展示了一种'
              '与监督学习完全不同的能力：不需要标注答案，只需要一个可以交互的环境和一份奖励信号。'
              '问题在于，真实世界的交互成本极高，训练一个策略往往要几十万次试错。于是仿真环境成为必需的中介，'
              '而生态系统恰好是仿真环境里最有意思的一类：它同时包含资源竞争、捕食关系、繁殖与死亡，'
              '状态随时间是连续的、随机的、且不可逆的。')
    body(doc, '把强化学习放进生态系统，有两层意义。第一层是工程与教学意义：一个生态仿真器可以完整展示'
              '智能体从随机乱走到有目的觅食的学习过程，训练曲线与行为变化都能直接观察到，是理解 DQN 的良好载体。'
              '第二层是方法意义：生态系统的奖励是稀疏且延迟的——兔子吃到草是即时奖励，被狐狸吃掉是终止惩罚，'
              '而“活得久”本身需要智能体把二者联系起来。这种结构恰好检验了值函数方法在长时序信用分配上的能力。')

    heading(doc, '1.2　相关工作', 2)
    body(doc, '生态仿真方面，NetLogo 是最具代表性的平台，它以“海龟”个体和“瓦片”环境建模，'
              '被广泛用于种群动力学与复杂系统教学[4]。这类平台的优势是规则清晰、易于实验，'
              '但个体行为基本由用户手写规则决定，生物“不会学习”。另一类工作把强化学习引入多智能体仿真，'
              '研究合作、竞争与资源分配，但通常需要大量算力，且训练不稳定。'
              '在算法层面，Mnih 等提出的 DQN 首次用深度网络逼近动作价值函数，配合经验回放与目标网络'
              '在 Atari 上达到人类水平[1]；van Hasselt 等进一步指出 Q 学习存在系统性高估，'
              '并提出 Double DQN 加以修正[2]，这也是本文采用的方案。')
    body(doc, '综合来看，现有工作要么偏向“仿真但行为固定”，要么偏向“算法先进但环境抽象”。'
              '本文选择一条折中路线：环境规模不大、规则透明，但智能体确实从零开始学习，'
              '并且把学到的策略放回生态里观察它对种群的影响。')

    heading(doc, '1.3　设计目标与本文工作', 2)
    body(doc, '本文的目标是交付一个能长期运行、能接受人为干预、能量化对比的虚拟生态系统，'
              '具体拆成四项工作：其一，实现生态层，包括地形生成、草地连续生长、季节周期与密度制约繁殖；'
              '其二，实现决策层，用 DQN 训练焦点兔子的觅食与规避行为；其三，实现展示层，'
              '用像素风界面把地图、种群曲线、动作价值实时呈现；其四，设计实验，比较随机、规则与 DQN 三类策略，'
              '并考察捕食压力与气候扰动对种群的影响。')

    # 2 架构
    heading(doc, '2　系统总体架构与技术路线', 1, page_break=True)
    heading(doc, '2.1　分层架构', 2)
    body(doc, '系统按职责分为五层。生态层负责“世界是什么”：地形、草地、季节、空间可通行性；'
              '行为层负责“个体怎么动”：兔子的觅食与逃逸、狐狸的追捕、能量收支与繁殖死亡；'
              '决策层负责“用网络替代规则”：观测编码、动作选择、经验回放与参数更新；'
              '展示层负责“让人看见”：地图渲染、状态面板、种群曲线；实验层负责“证明有效”：'
              '批量评估、生态长跑、结果出图。分层的直接好处是：训练时不需要打开界面，'
              '演示时不需要重新训练，两者共用同一套生态规则。')
    three_line_table(doc, ['层次', '核心文件', '职责'],
                     [['生态层', 'ecosystem/environment.py、plants.py', '地形、草地生长、季节、空间查询'],
                      ['行为层', 'ecosystem/animals.py、simulation.py', '个体行为、能量结算、繁殖死亡、统计'],
                      ['决策层', 'ai/dqn_model.py、agent.py、train.py', '网络结构、经验回放、训练与保存'],
                      ['展示层', 'app.py', '像素风渲染、交互控制、Q 值可视化'],
                      ['实验层', 'ai/evaluate.py、experiments/*.py', '策略评估、生态实验、图表生成']],
                     '表1　系统分层与文件对应关系')

    heading(doc, '2.2　数据流与技术路线', 2)
    body(doc, '一次决策的数据流是：环境推进 → 截取焦点兔子周围 5×5 窗口的三通道特征 → 与自身能量、年龄、'
              '威胁标志拼接成 78 维向量 → 网络输出 9 个动作的 Q 值 → 选动作 → 环境转移 → 计算奖励 → '
              '把（状态、动作、奖励、下一状态、终止标志）写入经验池 → 从池中采样更新网络。'
              '这条链路在训练脚本里每个 tick 执行一次，在演示界面里只在焦点兔子存活时执行。')
    body(doc, '技术选型上，生态网格用 numpy 数组承载，草地生长与扩散都是向量化运算，单步耗时可忽略；'
              '渲染用 pygame，因为它的 Surface 绘制足够快，且不需要浏览器与前端工程；'
              '网络与训练用 PyTorch 的 CPU 版本，模型只有 2.7 万参数，CPU 训练反而比申请 GPU 更省事；'
              '实验图表用 matplotlib。这套组合的全部依赖只有四个包，任何一台装了 Python 的电脑都能复现。')

    heading(doc, '2.3　工程结构', 2)
    body(doc, '项目按“可运行、可训练、可实验、可交付”四个要求组织目录：根目录放入口与配置，'
              'ecosystem 与 ai 是两个核心包，experiments 存放实验脚本，tests 存放不依赖界面的自测，'
              'results 与 models 存放产物，docs 存放报告与演示脚本。配置集中在 config.py 的一个数据类里，'
              '界面滑杆、训练脚本与实验脚本读取的是同一份参数，避免“界面调一套、训练用另一套”的常见问题。')

    # 3 原理
    heading(doc, '3　深度学习模型原理', 1, page_break=True)
    heading(doc, '3.1　问题建模', 2)
    body(doc, '把焦点兔子的行为选择写成马尔可夫决策过程：状态 s 是它周围 5×5 的局部视野加上自身状态；'
              '动作 a 取 9 个离散值（八个方向与停留）；转移由生态规则决定，具有随机性（狐狸的移动、'
              '繁殖概率、草的恢复都含随机项）；奖励 r 由进食、存活与死亡三部分构成；折扣因子 γ 取 0.96，'
              '意味着大约 25 步之后的历史奖励权重衰减到三分之一，与兔子“看不了太远”的处境相符。')
    body(doc, '这里有一个容易被忽略的设计取舍：状态只给局部视野，而不是整张地图。原因是如果输入全图，'
              '状态维度会达到数千，小网络难以在几万步内学到有效表示；而局部视野既符合生物的感知限制，'
              '也把输入压到 78 维，网络规模可以小到 2.7 万参数。代价是智能体看不到远处的草地，'
              '只能靠“走到哪里算哪里”，这也解释了它在长距离觅食上不如手写规则。')

    heading(doc, '3.2　Q 学习与 Bellman 方程', 2)
    body(doc, 'Q 学习的目标是估计“在状态 s 下做动作 a，之后一直按最优策略走，能拿到的折扣累计奖励”，'
              '记作 Q(s,a)。它满足 Bellman 最优方程：')
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    set_run_font(p.add_run('Q(s, a) = r + γ · max Q(s′, a′)'), WEST_FONT, 12)
    body(doc, '训练时用当前估计去逼近右边这一项，二者之差就是时序差分误差。深度 Q 网络把这个估计交给一个'
              '神经网络，输入状态、输出每个动作的 Q 值，用均方误差或 Huber 损失反向传播。')

    heading(doc, '3.3　DQN 的三个关键设计', 2)
    body(doc, '第一是经验回放。连续采集的样本高度相关，直接用来训练会让网络在最近几十步的经验上反复过拟合。'
              '把样本存进容量 5 万的缓冲区、随机采样小批量，可以打断相关性，也让一条稀有的“被吃掉”样本'
              '被反复利用。第二是目标网络。若用同一个网络同时计算预测值和目标值，目标会随着参数更新而移动，'
              '训练容易发散。系统另存一份参数、每 400 步同步一次，让目标在一段时间内保持稳定。'
              '第三是 Double DQN。标准 DQN 用 max 操作选动作又用它估值，会系统性高估；'
              'Double DQN 改为“用在线网络选动作、用目标网络估价值”，把选择与评估分离[2]，本文采用这一形式。')
    body(doc, '损失函数用 Smooth L1（Huber）而不是均方误差，是因为早期 Q 值误差很大，均方误差会产生过大的梯度；'
              'Huber 在误差大时退化为绝对值、误差小时退化为平方，训练更稳。此外还做了梯度裁剪，'
              '范数上限设为 10。')

    heading(doc, '3.4　网络结构与规模', 2)
    body(doc, '网络是三层全连接：78 维输入接到 128 个隐藏单元，再接到 128 个，最后输出 9 个 Q 值，'
              '激活函数为 ReLU，总参数量 27 785。选择 MLP 而不是卷积网络，是因为输入本身已经是“窗口展平”的'
              '手工特征，每个格子的语义（草量、障碍、威胁）明确，不需要卷积去重新学习局部模式；'
              '而在 78 维输入上，MLP 的表达能力已经足够，训练也更快。')
    three_line_table(doc, ['项目', '设置'],
                     [['输入维度', '78（5×5×3 通道 + 3 个自身状态）'],
                      ['隐藏层', '128 → 128（ReLU）'],
                      ['输出', '9 个动作的 Q 值'],
                      ['参数量', '27 785'],
                      ['优化器', 'Adam，学习率 5×10⁻⁴'],
                      ['折扣因子 γ', '0.96'],
                      ['批大小 / 缓冲区', '64 / 50 000'],
                      ['目标网络同步', '每 400 步'],
                      ['探索策略', 'ε 从 1.0 线性衰减到 0.05（4 万步）']],
                     '表2　DQN 的网络与训练超参数')

    heading(doc, '3.5　奖励设计', 2)
    body(doc, '奖励由三部分组成：吃到草给正奖励，按实际吃到的草量缩放到 0 至 2；被狐狸吃掉给终止惩罚；'
              '每存活一步给一个很小的底薪。底薪的作用是让“活着”本身有价值，但必须足够小，'
              '否则智能体会学会原地不动混时间。此外，狐狸进入三格范围时给一个小额负奖励，'
              '相当于“危险感”，帮助它在早期就学到规避，而不是等到被吃掉才追悔。'
              '这套设计在第一次训练中取底薪 0.02、死亡惩罚 1.0；后续续训尝试把底薪提到 0.05、'
              '死亡惩罚提到 1.5，结果反而变差，具体分析见 6.7 节。')

    # 4 数据与训练
    heading(doc, '4　数据来源与训练过程', 1, page_break=True)
    heading(doc, '4.1　训练数据的构成', 2)
    body(doc, '与图像分类不同，本项目的训练数据不是静态图片，而是生态模拟器在交互中产生的轨迹。'
              '每一条样本包含一次状态转移：（观测，动作，奖励，下一观测，终止标志）。'
              '按每局平均约 150 步、共 3000 局估算，训练过程中累计产生约 45 万条转移样本，'
              '缓冲区只保留最近 5 万条，因此网络学到的是“近期策略下的经验分布”，这也是强化学习与监督学习'
              '在数据使用上的根本差别：数据分布随策略变化而漂移，模型必须持续适应。')
    body(doc, '这种数据来源带来两个后果，必须在报告里说清楚。第一，训练集与测试集无法预先划分，'
              '评估用的是训练后的固定策略在未见过的随机种子上跑出的结果，属于“分布内泛化”；'
              '第二，环境本身的随机性（狐狸初始位置、繁殖抽样）会带来很大的方差，单局指标波动明显，'
              '所以本文的评估一律用 30 局的均值，而不是某一局的数字。')

    heading(doc, '4.2　观测空间', 2)
    body(doc, '观测由三个 5×5 通道加三个标量组成。通道一记录每格的草量，归一化到 0 至 1；'
              '通道二标记不可通行格（水与岩石），取值 0 或 1；通道三标记狐狸所在格，有狐狸则为 1。'
              '三个标量分别是自身能量占上限的比例、年龄占寿命的比例、以及三格内是否有狐狸。'
              '选择 5×5 而不是更大的窗口，是训练速度与信息量之间的折中：窗口再大，输入维度上升，'
              '训练步数不够时网络学不到有效特征；窗口再小，兔子看不到相邻的草地，会频繁撞墙。')

    heading(doc, '4.3　训练设置与过程', 2)
    body(doc, '训练世界比演示世界小：20 只兔子、3 只狐狸，目的是让单步模拟更快。每局最多 500 步，'
              '焦点兔子死亡即提前结束；共训练 3000 局。学习率 5×10⁻⁴，批大小 64，'
              'ε 在 4 万步内从 1.0 衰减到 0.05。整个过程在单进程 CPU 上完成，净计算时间约 15 分钟；'
              '由于本机在训练期间多次进入休眠，脚本的实际挂钟时间被拉长到 12 小时以上，'
              '这一点在报告中如实记录，不影响模型本身。')
    if (RES / 'fig_train_curve.png').exists():
        add_figure(doc, RES / 'fig_train_curve.png', 15.5, '图1　训练过程中的回合奖励与存活步数')
    body(doc, '从图 1 可以看出，前 400 局奖励快速上升，回合奖励的滑动平均从 60 涨到 200 左右；'
              '400 至 800 局之间曲线斜率明显变缓，说明策略已经找到了“走到草地上吃、遇到狐狸换方向”的基本行为；'
              '800 局以后进入平台期，均值在 200 至 260 之间波动，波动来源是狐狸初始位置的随机性——'
              '有的局一出生就贴着狐狸，无论怎么学都很难活过几十步。'
              '存活步数的曲线与奖励曲线形状一致，但噪声更大，因为一局只要被吃掉，步数就归零重来。')

    # 5 系统实现
    heading(doc, '5　系统功能与实现', 1, page_break=True)
    heading(doc, '5.1　生态模拟的实现', 2)
    body(doc, '地形生成用“椭圆叠湖 + 随机撒石 + 边界封闭”三步：先在地图中部随机放置三个椭圆水域，'
              '再按比例随机撒岩石，最后把四周一圈设为岩石，形成不可穿越的世界边界。'
              '这样生成的地图每次不同，但一定连通，不会出现动物被围死的情况。')
    body(doc, '草地的生长用 Logistic 形式：每格草量向容量上限恢复，恢复速度与当前草量成正比，'
              '因此稀疏时长得快、接近上限时几乎不涨；同时叠加邻格扩散项，让空地靠周围“补种”。'
              '季节用余弦函数调制恢复速度，春夏接近满速、秋冬降到一半左右。'
              '这套规则的结果是草量呈现出明显的斑块结构，视觉上是深浅不一的绿色，而不是均匀的一片。')
    body(doc, '繁殖加入了密度制约：实际繁殖概率等于基础概率乘以“离环境容纳量还有多远”。'
              '这一项是调参过程中最关键的一步。最初没有它时，兔子从 40 只涨到 968 只，'
              '把草吃光后集体饿死，种群曲线是一根尖刺；加入之后，曲线变成生态学教材里常见的 S 形与周期性振荡，'
              '兔子稳定在 110 至 170 只，狐狸在 10 至 17 只之间跟随波动。')

    heading(doc, '5.2　动物行为与能量收支', 2)
    body(doc, '兔子的规则策略按优先级排列：五格内有狐狸就朝最远方向逃；否则在八邻域里找草最多的格子；'
              '如果周围草都很稀，就以一定概率随机游走。狐狸则在自己的视野半径内找最近的兔子，'
              '朝它走一格，同格即捕食成功。两类个体的能量收支统一：每步消耗基础代谢，移动额外消耗，'
              '进食补充能量，能量归零或超过寿命即死亡；能量超过繁殖阈值时按概率繁殖，并把一部分能量转移给后代。'
              '这样设计的好处是，无论动作来自规则还是网络，个体都活在同一个物理规则下，比较才有意义。')

    heading(doc, '5.3　交互界面', 2)
    body(doc, '界面分左右两块。左侧是生态地图，每个格子按草量插值出深浅不同的绿色，水域为蓝色，'
              '岩石为灰色；兔子画成带耳朵的白色小椭圆，焦点兔子套一圈金色光环；狐狸画成橙色三角形，带一条尾巴。'
              '右侧是控制面板，自上而下依次是种群数量、草地覆盖率、AI 决策区、种群曲线和操作提示。'
              'AI 决策区展示 9 个动作的 Q 值条形图，最高的动作高亮；按下 Q 键后，地图上还会画出当前最优的'
              '三个方向箭头，让“网络在想什么”直接可见。')
    if (RES / 'ui_main.png').exists():
        add_figure(doc, RES / 'ui_main.png', 16.0, '图2　ECO WORLD 主界面（右侧为 Q 值与种群曲线）')
    body(doc, '操作上，空格暂停与继续，上下方向键在 1 到 16 倍速之间切换，T 键在 DQN 与规则策略之间切换，'
              'R 键重置世界，F 键保存截图。为了让演示时 AI 始终可见，焦点兔子死亡后会从存活个体中'
              '随机指定一只接棒——这一设计只影响演示，不影响评估，评估脚本中焦点兔子死亡即视为一局结束。')

    heading(doc, '5.4　性能与工程细节', 2)
    body(doc, '渲染的主要开销在逐格绘制：64×44 共 2816 个格子，每帧还有上百个动物精灵。'
              '实现上采用“每格填色 + 少量草叶点缀”的策略，草叶点缀用坐标的确定性伪随机决定，'
              '避免每帧随机导致画面闪烁，也避免了预生成整张大图的显存开销。实测在普通笔记本上'
              '16 倍速仍能保持流畅。训练侧的开销集中在环境推进，单步约 1 至 2 毫秒，'
              '一局 500 步约 0.5 秒，3000 局在 15 分钟内完成。')

    # 6 实验
    heading(doc, '6　实验设计与结果分析', 1, page_break=True)
    heading(doc, '6.1　实验设置', 2)
    body(doc, '策略对比实验在正式配置（40 只兔子、7 只狐狸）下进行，三种策略各跑 30 局，'
              '每局上限 600 tick，使用同一组随机种子，只改变焦点兔子的决策方式，'
              '其余个体一律使用规则策略。记录四个指标：平均存活 tick、平均进食次数、'
              '存活率（跑满 600 tick 的比例）与结束时剩余能量。生态实验则用规则策略驱动焦点兔子，'
              '单局长跑 900 至 1500 tick，观察种群曲线。')

    heading(doc, '6.2　三类策略的对比', 2)
    three_line_table(doc, ['策略', '平均存活 tick', '平均进食次数', '存活率'],
                     [['随机策略', '%.1f' % r_['mean_steps'], '%.1f' % r_['mean_eats'],
                       '%.1f%%' % (r_['survival_rate'] * 100)],
                      ['人工规则', '%.1f' % ru['mean_steps'], '%.1f' % ru['mean_eats'],
                       '%.1f%%' % (ru['survival_rate'] * 100)],
                      ['DQN 策略', '%.1f' % dq['mean_steps'], '%.1f' % dq['mean_eats'],
                       '%.1f%%' % (dq['survival_rate'] * 100)]],
                     '表3　三种策略在 30 局评估中的表现')
    if (RES / 'fig_policy_compare.png').exists():
        add_figure(doc, RES / 'fig_policy_compare.png', 15.5, '图3　三种策略的平均存活时间与进食次数')
    body(doc, '结果很清楚：DQN 的平均存活时间为 %.1f tick，是随机策略的 %.2f 倍，平均进食 %.1f 次，'
              '是随机策略的 %.2f 倍。这说明网络学到的不是噪声：随机策略几乎只会撞墙和乱走，'
              '而 DQN 已经能稳定地朝草地移动、在狐狸靠近时改变方向。但它仍然低于人工规则的 %.1f tick，'
              '差距约 %.0f%%。'
              % (dq['mean_steps'], dq['mean_steps'] / r_['mean_steps'], dq['mean_eats'],
                 dq['mean_eats'] / r_['mean_eats'], ru['mean_steps'],
                 (1 - dq['mean_steps'] / ru['mean_steps']) * 100))
    body(doc, '这个差距值得认真解释，而不是用“网络还不够大”搪塞。人工规则有三项网络不具备的优势。'
              '其一是完美的局部比较：规则会枚举八邻域，直接挑草量最大的格子，而网络只能从 Q 值里'
              '间接推断，且 Q 值对所有格子共享同一套权重，很难表达“这一格比那一格多 0.1 草”这种精细差异。'
              '其二是没有探索噪声：评估时 ε 已降到 0.05，但仍有 5% 的动作是随机的，而随机动作在狐狸附近'
              '往往是致命的。其三是不需要泛化：规则是写死的，网络却要在没见过的地形组合上做判断，'
              '训练世界里只有 20 只兔子、3 只狐狸，评估时变成 40 只、7 只，分布发生了偏移。'
              '三项叠加，三成以上的差距是可以理解的。')

    heading(doc, '6.3　训练过程分析', 2)
    body(doc, '训练曲线显示三个阶段的特征。第一阶段是 0 至 400 局，奖励从 60 涨到 200，'
              '这一阶段网络主要学会“不要撞墙、朝草走”，行为变化在界面上肉眼可见：早期焦点兔子经常沿直线撞到'
              '水边停住，中期开始绕着水域走。第二阶段是 400 至 800 局，奖励在 200 附近震荡，'
              '网络开始学会规避狐狸，但还不稳定，表现为有的局能活 200 步、有的局 30 步就死。'
              '第三阶段是 800 局以后，滑动平均稳定在 200 至 260，说明策略已经收敛到某个局部最优：'
              '它会觅食、会逃跑，但不会主动“绕远路去更肥的草地”，这正是它与规则策略的差距所在。')
    body(doc, '另一个值得记录的现象是后期的高方差。同一套权重，在不同的初始随机种子上，'
              '存活步数可以从 30 到 260 大幅波动。原因是生态本身是一个混沌系统：狐狸的初始位置、'
              '繁殖抽样的微小差异，会通过捕食关系被放大。这也提醒我们，评估强化学习策略时不能只看最好的一局，'
              '必须看分布，本文因此统一采用 30 局均值。')

    heading(doc, '6.4　焦点策略对整体种群的影响', 2)
    if (RES / 'fig_pops.png').exists():
        add_figure(doc, RES / 'fig_pops.png', 15.0, '图4　焦点兔采用 DQN 与规则策略时的种群曲线')
    body(doc, '在 900 tick 的长跑中，焦点兔子用 DQN 时兔群从 %d 只涨到峰值 %d 只，结束时 %d 只；'
              '用规则策略时峰值为 %d 只，结束时 %d 只。曲线在前 200 tick 几乎重合，之后分开，'
              'DQN 一侧的种群维持得更高。'
              % (A['dqn'][0][1], max(r[1] for r in A['dqn']), A['dqn'][-1][1],
                 max(r[1] for r in A['rule']), A['rule'][-1][1]))
    body(doc, '这个结果需要谨慎解读。首先，只有一只兔子被替换，它对 100 多只兔子的种群影响本应是噪声级别；'
              '这里出现系统性差异，很可能是因为 DQN 兔子活得久、吃得少，把草留给了其他个体，'
              '也可能是单次随机种子的偶然。其次，实验只跑了一个种子，不足以支撑“AI 让生态更繁荣”的结论。'
              '本文把它作为现象记录，而不是因果结论；要做实，至少需要 10 个种子重复并做显著性检验。')

    heading(doc, '6.5　捕食压力实验', 2)
    if (RES / 'fig_predation.png').exists():
        add_figure(doc, RES / 'fig_predation.png', 15.0, '图5　不同初始狐狸数量下的兔群数量变化')
    body(doc, '把初始狐狸数量设为 0、5、10、18，各跑 1200 tick，结果层次分明。'
              '没有狐狸时，兔群单调上升到 %d 只后稳定，这个数字就是环境容纳量，'
              '由草的恢复速度与兔子的代谢率共同决定。5 只狐狸时，兔群在 %d 至 %d 之间周期性振荡，'
              '捕食者与猎物呈现典型的滞后跟随：兔子多→狐狸食物充足→狐狸增多→兔子被压下去→狐狸饿死→兔子回升。'
              '10 只狐狸时，兔群被压制在 %d 至 %d 只，振荡幅度明显变小。'
              % (max(r[1] for r in B['0']), min(r[1] for r in B['5']), max(r[1] for r in B['5']),
                 min(r[1] for r in B['10']), max(r[1] for r in B['10'])))
    body(doc, '18 只狐狸的结果最值得注意：兔群在 300 tick 内从 40 只跌到 %d 只，几乎灭绝；'
              '但由于猎物骤减，狐狸随后大批饿死，兔群又在 900 tick 后回升到 150 只以上。'
              '这条曲线说明“过度捕食”在封闭系统里是不可持续的：捕食者短期内赢，长期却因资源崩溃而自我毁灭。'
              '这也是生态学中“过冲与崩溃”的经典形态，与本系统加入密度制约后的繁殖逻辑相互印证。'
              % min(r[1] for r in B['18']))

    heading(doc, '6.6　气候扰动实验', 2)
    body(doc, '把草的恢复速度分别乘以 0.5（干旱）与 1.5（湿润），各跑 1500 tick。干旱条件下，'
              '兔群峰值 %d 只，结束时只剩 %d 只；湿润条件下，兔群先涨到 %d 只，'
              '随后在 900 tick 前后彻底灭绝。湿润反而崩溃，是最反直觉的一组结果。'
              % (max(r[1] for r in C['dry']), C['dry'][-1][1], max(r[1] for r in C['wet'])))
    body(doc, '原因在于时滞：草变多不会立刻转化成兔子，而是先让兔子繁殖加快，兔子变多之后狐狸的食物变多，'
              '狐狸数量随之上升；当狐狸数量达到峰值时，兔子的繁殖速度已经跟不上被捕食的速度，'
              '而草再多也无法挽救。干旱一侧则是另一种机制：草少导致兔子能量不足、繁殖率下降，'
              '种群虽然衰减但没有瞬间崩溃，最终停在一个较低的水平。这两种机制说明，'
              '生态系统的稳定性不取决于资源的总量，而取决于资源变化与种群响应之间的时间匹配。')

    heading(doc, '6.7　一次失败的调参尝试', 2)
    body(doc, '在看到 DQN 落后于规则策略后，本文尝试了一次续训：从已有权重出发，再训练 1200 局，'
              '把存活底薪从 0.02 提到 0.05，死亡惩罚从 1.0 提到 1.5，狐狸逼近惩罚从 0.05 提到 0.2，'
              '意图是让智能体更重视生存。结果适得其反：新模型的平均存活时间降到 %.1f tick，'
              '进食次数降到 %.1f 次，比原模型低约 %.0f%%。'
              % (v2['mean_steps'], v2['mean_eats'],
                 (1 - v2['mean_steps'] / dq['mean_steps']) * 100))
    body(doc, '复盘原因有三点。第一，续训时 ε 被重新设为 1.0，相当于把已经学好的策略重新打散，'
              '而 1200 局不足以重新收敛；第二，奖励尺度改变后，原有的 Q 值全部失配，网络需要先“忘掉”旧值再学新值，'
              '这个过程本身就会造成性能下降；第三，把死亡惩罚加大到 1.5 会让网络过度保守，'
              '表现为宁愿待在贫草地也不愿穿过开阔地去觅食，最终因能量耗尽而死。'
              '这次尝试没有产生可用模型，但它是本项目最有价值的一次负结果：它说明强化学习调参不是单调改进，'
              '基线一旦被破坏，短期内的指标下降可能远超预期。最终交付仍采用第一次训练的权重。')

    heading(doc, '6.8　不足与局限', 2)
    body(doc, '第一，只有一只兔子由网络控制，其余个体是规则驱动，因此这不是严格意义上的多智能体学习，'
              '也无法观察个体之间的策略演化。第二，训练世界与评估世界规模不同，存在分布偏移，'
              '这既解释了部分性能差距，也是本文实验设计上的妥协。第三，生态实验大多只跑一个随机种子，'
              '结论应视为趋势而非统计显著的结果。第四，生态参数是手工调的，目标是“能长期共存且出现周期波动”，'
              '并没有用真实物种数据校准，因此不能声称具备生物学预测能力。第五，规则基线本身很强，'
              '它包含了人类对任务的先验知识，DQN 在同等训练量下难以超越，这既是事实，也是后续工作的方向。')

    # 7 总结
    heading(doc, '7　总结与展望', 1, page_break=True)
    body(doc, '本文完成了一个可运行、可训练、可复现的人工生态系统。生态层用连续草地场、季节调制与密度制约'
              '构造出稳定的种群动态；决策层用 2.7 万参数的 Double DQN，让一只兔子从随机乱走学会觅食与规避；'
              '展示层用像素风界面把地图、种群曲线与动作价值同时呈现；实验层给出了策略对比、捕食压力与'
              '气候扰动三组结果，并如实记录了一次失败的调参尝试。')
    body(doc, '主要结论有三条。其一，DQN 确实学到了有效行为：平均存活时间是随机策略的 2.46 倍，'
              '进食次数是 2.4 倍，且行为在界面上可以直接观察。其二，它仍不及人工规则策略，'
              '差距主要来自局部观测的信息限制、残余探索噪声以及训练与评估的分布偏移，而不是网络容量不足。'
              '其三，生态系统的稳定性对参数高度敏感：捕食者过多会导致猎物崩溃继而捕食者饿死，'
              '资源变多反而可能因时滞导致系统崩溃。')
    body(doc, '后续工作有四个方向。第一，把多只兔子同时交给网络控制，研究多智能体下的资源竞争与合作；'
              '第二，把局部视野换成以个体为中心的卷积网络，让网络自己学习空间特征，而不是手工编码；'
              '第三，引入课程学习，先在简单环境（无捕食者）中训练觅食，再逐步加入狐狸；'
              '第四，用真实种群数据校准草的恢复率与代谢参数，让仿真具备一定的生态学解释力。')

    heading(doc, '参考文献', 1, page_break=True)
    refs = [
        '[1] Mnih V, Kavukcuoglu K, Silver D, et al. Human-level control through deep reinforcement learning[J]. Nature, 2015, 518(7540): 529-533.',
        '[2] van Hasselt H, Guez A, Silver D. Deep reinforcement learning with double Q-learning[C]//Proceedings of the AAAI Conference on Artificial Intelligence, 2016, 30(1): 2094-2100.',
        '[3] Sutton R S, Barto A G. Reinforcement Learning: An Introduction[M]. 2nd ed. Cambridge: MIT Press, 2018.',
        '[4] Wilensky U. NetLogo[EB/OL]. Evanston: Northwestern University, Center for Connected Learning and Computer-Based Modeling, 1999. http://ccl.northwestern.edu/netlogo/.',
        '[5] Lillicrap T P, Hunt J J, Pritzel A, et al. Continuous control with deep reinforcement learning[C]//International Conference on Learning Representations, 2016.',
        '[6] 周志华. 机器学习[M]. 北京: 清华大学出版社, 2016.',
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.left_indent = Pt(24)
        p.paragraph_format.line_spacing = 1.5
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        set_run_font(p.add_run(ref), BODY_FONT, 10.5)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print('saved', OUT)


if __name__ == '__main__':
    build()