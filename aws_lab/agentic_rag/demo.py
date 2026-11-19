"""Offline scripted walkthrough using real LangGraph and tool code, simulated AWS boundaries."""
from pathlib import Path
import sys
import json
import re
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]))
sys.path.insert(0,str(ROOT/'src'))
from lab import Search
from cloud_tools import build_tools
from worker import run_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration,ChatResult

class DemoTable:
    def __init__(self):self.ids=[]
    def get_item(self,**kwargs):return {'Item':{'query_ids':self.ids}}
    def update_item(self,**kwargs):self.ids.extend(kwargs['ExpressionAttributeValues'][':query'])

class DemoKB:
    def retrieve(self,**kwargs):
        return {'retrievalResults':[{'content':{'text':h['text']},'location':{'s3Location':{'uri':'s3://fictional/'+h['source']}},'score':h['score']}
                for h in Search().retrieve(kwargs['retrievalQuery']['text'])]}

class DemoAthena:
    def start_query_execution(self,**kwargs):
        query=kwargs['QueryString']
        dept=re.search(r"department='([^']+)'",query).group(1)
        year=re.search(r"year='(\d+)'",query).group(1)
        month=re.search(r"month='(\d+)'",query).group(1)
        self.rows=[r for r in json.loads((ROOT/'data'/'expected_spend.json').read_text())['aggregates']
                   if r['department']==dept and r['year']==year and r['month']==month]
        return {'QueryExecutionId':'demo-query-1'}
    def get_query_execution(self,**kwargs):
        return {'QueryExecution':{'WorkGroup':'demo','Status':{'State':'SUCCEEDED'}}}
    def get_query_results(self,**kwargs):
        names=['department','total_inr','expense_count']
        rows=[{'Data':[{'VarCharValue':name} for name in names]}]
        rows.extend({'Data':[{'VarCharValue':str(row[name])} for name in names]} for row in self.rows)
        return {'ResultSet':{'ResultSetMetadata':{'ColumnInfo':[{'Name':name} for name in names]},'Rows':rows}}

class DemoModel(BaseChatModel):
    @property
    def _llm_type(self):return 'scripted-aws-learning-fixture'
    def bind_tools(self,tools,**kwargs):return self
    def _generate(self,messages,**kwargs):
        count=sum(isinstance(m,AIMessage) for m in messages)
        if count==0:
            calls=[{'name':'search_knowledge','args':{'question':'domestic hotel reimbursement cap'},'id':'kb','type':'tool_call'},
                   {'name':'query_spend','args':{'department':'engineering','year':2026,'month':10},'id':'sql','type':'tool_call'}]
            msg=AIMessage(content='',tool_calls=calls)
        elif count==1:
            msg=AIMessage(content='',tool_calls=[{'name':'calculate','args':{'expression':'125000 / 5000'},'id':'calc','type':'tool_call'}])
        else:
            msg=AIMessage(content='SCRIPTED EXPECTED ANSWER: October engineering spend INR 125000 / INR 5000 nightly cap = 25 equivalent hotel nights. This is arithmetic, not available budget or travel approval. [KB-1-1] [demo-query-1]')
        return ChatResult(generations=[ChatGeneration(message=msg)])

def main():
    trace=[]
    tools=build_tools({'athena':DemoAthena(),'kb':DemoKB(),'table':DemoTable()},
                     {'DATABASE_NAME':'demo','ATHENA_WORKGROUP':'demo','KNOWLEDGE_BASE_ID':'demo'},'demo-job',trace)
    result=run_agent('Compare October engineering spend with the nightly hotel cap.',DemoModel(),tools)
    print(json.dumps({'mode':'OFFLINE SCRIPTED DEMO - no AWS calls or LLM inference',**result,'tool_trace':trace},indent=2))

if __name__=='__main__':main()
