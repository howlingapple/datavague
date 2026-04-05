#!/usr/bin/env python3
"""
Skill 管理命令

提供 Skill 列表、测试等功能
"""

import sys
import asyncio
from pathlib import Path
from typing import List

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from cli.utils.console import Console
from agent_runtime.skills.loader import SkillsLoader
from agent_runtime.skills.parser import SkillParser


class SkillCommand:
    """Skill 管理命令"""
    
    def __init__(self, console: Console = None):
        self.console = console or Console()
        self.skills_dir = Path(__file__).parent.parent.parent / "skills"
        
    def list(self):
        """列出所有 Skills"""
        self.console.header("Available Skills", width=50)
        
        if not self.skills_dir.exists():
            self.console.error(f"Skills 目录不存在: {self.skills_dir}")
            return
        
        skills = []
        for skill_dir in self.skills_dir.iterdir():
            if skill_dir.is_dir():
                skill_md = skill_dir / "SKILL.md"
                if skill_md.exists():
                    try:
                        parser = SkillParser()
                        # 使用 parse 方法传入目录路径
                        parsed = parser.parse(skill_dir)
                        if parsed:
                            skills.append({
                                "name": parsed.name,
                                "description": parsed.description[:50] + "..." if len(parsed.description) > 50 else parsed.description,
                                "version": parsed.metadata.version,
                                "tags": ", ".join(parsed.metadata.tags[:3]),
                            })
                        else:
                            errors = parser.get_errors()
                            if errors:
                                self.console.warning(f"解析 {skill_dir.name} 失败: {errors[-1]}")
                            parser.clear_errors()
                    except Exception as e:
                        self.console.warning(f"解析 {skill_dir.name} 失败: {e}")
        
        if not skills:
            self.console.print("(没有找到 Skills)")
            return
        
        # 打印表格
        headers = ["Name", "Version", "Tags", "Description"]
        rows = [[s["name"], s["version"], s["tags"], s["description"]] for s in skills]
        self.console.table(headers, rows, widths=[15, 10, 15, 30])
        self.console.print(f"\n总计: {len(skills)} 个 Skills")
        
    def show(self, skill_name: str):
        """
        显示 Skill 详情
        
        Args:
            skill_name: Skill 名称
        """
        skill_dir = self.skills_dir / skill_name
        skill_md = skill_dir / "SKILL.md"
        
        if not skill_md.exists():
            self.console.error(f"Skill 未找到: {skill_name}")
            return
        
        try:
            parser = SkillParser()
            # 使用 parse 方法传入目录路径
            parsed = parser.parse(skill_dir)
            
            if not parsed:
                self.console.error(f"解析失败: {parser.get_errors()}")
                return
            
            self.console.header(f"Skill: {parsed.name}", width=50)
            self.console.print(f"描述: {parsed.description}")
            self.console.print(f"类别: {parsed.category}")
            self.console.print(f"版本: {parsed.metadata.version}")
            self.console.print(f"标签: {', '.join(parsed.metadata.tags)}")
            self.console.print(f"工具: {', '.join(parsed.metadata.tools)}")
            
        except Exception as e:
            self.console.error(f"解析失败: {e}")
            
    async def test(self, skill_name: str):
        """
        测试 Skill
        
        Args:
            skill_name: Skill 名称
        """
        from cli.core.runtime_client import RuntimeClient
        
        self.console.info(f"测试 Skill: {skill_name}")
        
        # 构造测试查询
        test_queries = {
            "calculator": "帮我计算 123 + 456",
            "pii-detector": "张三的手机号是13812345678",
            "pii-masker": "请将以下信息脱敏：张三，身份证号110101199001011234",
        }
        
        query = test_queries.get(skill_name, f"测试 {skill_name}")
        
        client = RuntimeClient()
        await client.initialize()
        
        try:
            self.console.print(f"输入: {query}")
            self.console.separator()
            
            response = await client.chat(query)
            
            if response.get("success"):
                content = response.get("content", "")
                self.console.assistant(content)
                
                tool_calls = response.get("tool_calls", [])
                if tool_calls:
                    self.console.success(f"Skill 调用成功: {', '.join(tc.get('name') for tc in tool_calls)}")
                else:
                    self.console.warning("Skill 未被调用")
            else:
                self.console.error(response.get("error", "未知错误"))
                
        finally:
            await client.close()
