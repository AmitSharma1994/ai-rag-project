"""Offline boundaries and actual LangGraph execution; no AWS account or model calls."""
from pathlib import Path
import sys
import json
import os
import time
import unittest
from unittest.mock import Mock, patch
from botocore.exceptions import ClientError

HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE.parents[1]))
sys.path.insert(0,str(HERE/'src'))
import api
import worker
from cloud_tools import build_tools, spend_sql
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration,ChatResult

def condition_error():
    return ClientError({'Error':{'Code':'ConditionalCheckFailedException','Message':'test'}},'Test')

class Table:
    def __init__(self): self.items={}
    def put_item(self,Item,**kwargs):
        if Item['job_id'] in self.items: raise condition_error()
        self.items[Item['job_id']]=dict(Item)
    def get_item(self,Key,**kwargs): return {'Item':self.items.get(Key['job_id'],{})}
    def update_item(self,Key,ExpressionAttributeValues,**kwargs):
        values=ExpressionAttributeValues; item=self.items[Key['job_id']]
        if ':query' in values: item.setdefault('query_ids',[]).extend(values[':query'])
        elif ':queued' in values:
            if item['status']!='QUEUE_PENDING': raise condition_error()
            item['status']='QUEUED'

class RuntimeTests(unittest.TestCase):
    def event(self,owner='arn:test:alice',question='annual leave',request='request-123'):
        return {'requestContext':{'identity':{'userArn':owner}},'httpMethod':'POST','resource':'/jobs',
                'body':json.dumps({'question':question,'request_id':request})}

    @patch.dict(os.environ,{'QUEUE_URL':'test-queue'})
    def test_submission_idempotency_and_conflict(self):
        table,sqs=Table(),Mock()
        first=api.handle(self.event(),table,sqs)
        second=api.handle(self.event(),table,sqs)
        self.assertEqual(first['body'],second['body'])
        self.assertEqual(len(table.items),1)
        sqs.send_message.assert_called_once()
        self.assertEqual(api.handle(self.event(question='changed'),table,sqs)['statusCode'],409)

    @patch.dict(os.environ,{'QUEUE_URL':'test-queue'})
    def test_queue_send_failure_is_recoverable(self):
        table,sqs=Table(),Mock()
        sqs.send_message.side_effect=RuntimeError('network')
        with self.assertRaises(RuntimeError): api.handle(self.event(),table,sqs)
        self.assertEqual(next(iter(table.items.values()))['status'],'QUEUE_PENDING')
        sqs.send_message.side_effect=None
        self.assertEqual(api.handle(self.event(),table,sqs)['statusCode'],202)
        self.assertEqual(len(table.items),1)

    @patch.dict(os.environ,{'QUEUE_URL':'test-queue'})
    def test_owner_and_expiration_enforced(self):
        table,sqs=Table(),Mock()
        job_id=json.loads(api.handle(self.event(),table,sqs)['body'])['job_id']
        event=self.event(owner='arn:test:bob')
        event.update({'httpMethod':'GET','resource':'/jobs/{job_id}','pathParameters':{'job_id':job_id}})
        self.assertEqual(api.handle(event,table,sqs)['statusCode'],404)
        event['requestContext']['identity']['userArn']='arn:test:alice'
        self.assertEqual(api.handle(event,table,sqs)['statusCode'],200)
        table.items[job_id]['expires_at']=0
        self.assertEqual(api.handle(event,table,sqs)['statusCode'],404)
        self.assertEqual(api.handle({},table,sqs)['statusCode'],403)

    def test_sql_allowlist_and_partitions(self):
        sql=spend_sql('ai_lab','spend','engineering',2026,10)
        self.assertIn("year='2026' AND month='10'",sql)
        self.assertNotIn('SELECT *',sql)
        for dept in ['engineering\'; DROP TABLE spend;--','legal']:
            with self.assertRaises(ValueError): spend_sql('ai_lab','spend',dept,2026,10)
        with self.assertRaises(ValueError): spend_sql('ai_lab','spend','sales',2026,13)

    def test_query_ownership_and_results(self):
        table=Table(); table.items['job']={'job_id':'job'}
        athena=Mock(); athena.start_query_execution.return_value={'QueryExecutionId':'query-1'}
        athena.get_query_execution.return_value={'QueryExecution':{'WorkGroup':'wg','Status':{'State':'SUCCEEDED'},'Statistics':{'DataScannedInBytes':100}}}
        athena.get_query_results.return_value={'ResultSet':{'ResultSetMetadata':{'ColumnInfo':[{'Name':n} for n in ['department','total_inr','expense_count']]},
             'Rows':[{'Data':[{'VarCharValue':v} for v in values]} for values in [('department','total_inr','expense_count'),('engineering','125000.00','3')]]}}
        trace=[]
        tools={t.name:t for t in build_tools({'athena':athena,'kb':Mock(),'table':table},
             {'DATABASE_NAME':'ai_lab','ATHENA_WORKGROUP':'wg','KNOWLEDGE_BASE_ID':'kb'},'job',trace)}
        with self.assertRaises(PermissionError): tools['get_spend_result'].invoke({'query_id':'other'})
        athena.get_query_execution.assert_not_called()
        result=json.loads(tools['query_spend'].invoke({'department':'engineering','year':2026,'month':10}))
        self.assertEqual(result['rows'][0]['total_inr'],'125000.00')
        self.assertEqual(trace[0]['tool'],'query_spend')

    def test_actual_graph_multi_tool_flow_and_limits(self):
        from langchain_core.tools import tool
        @tool
        def evidence(question:str)->str:
            """Return test evidence."""
            return 'hotel cap 5000; spend 125000'
        @tool
        def arithmetic(expression:str)->str:
            """Return known test calculation."""
            return '25'
        class Model(BaseChatModel):
            loop: bool=False
            @property
            def _llm_type(self):return 'test-only'
            def bind_tools(self,tools,**kwargs):return self
            def _generate(self,messages,**kwargs):
                calls=sum(isinstance(m,AIMessage) for m in messages)
                if calls==0 or self.loop:
                    msg=AIMessage(content='',tool_calls=[{'name':'evidence','args':{'question':'test'},'id':f'c{calls}','type':'tool_call'}])
                elif calls==1:
                    msg=AIMessage(content='',tool_calls=[{'name':'arithmetic','args':{'expression':'125000/5000'},'id':'calc','type':'tool_call'}])
                else:msg=AIMessage(content='25 equivalent hotel nights; not a budget authorization.')
                return ChatResult(generations=[ChatGeneration(message=msg)])
        result=worker.run_agent('compare',Model(),[evidence,arithmetic])
        self.assertEqual(result['model_calls'],3); self.assertEqual(result['tool_calls'],2)
        with self.assertRaisesRegex(RuntimeError,'Model call budget'):
            worker.run_agent('loop',Model(loop=True),[evidence])
        with self.assertRaises(TimeoutError): worker.run_agent('q',Model(),[evidence],lambda:1000)

    def test_worker_failed_job_persisted(self):
        table=Mock()
        table.update_item.return_value={'Attributes':{'question':'test'}}
        with patch.dict(os.environ,{'MODEL_ID':'NOT_CONFIGURED','KNOWLEDGE_BASE_ID':'NOT_CONFIGURED'}):
            worker.process('job',table,Mock())
        values=table.update_item.call_args.kwargs['ExpressionAttributeValues']
        self.assertEqual(values[':failed'],'FAILED')
        self.assertEqual(values[':error'],'ValueError')

    def test_completed_sqs_redelivery_does_not_repeat_work(self):
        table=Mock(); table.update_item.side_effect=condition_error()
        table.get_item.return_value={'Item':{'status':'SUCCEEDED','expires_at':int(time.time())+1000}}
        with patch.object(worker,'run_agent') as run:
            worker.process('job',table,Mock())
            run.assert_not_called()

if __name__=='__main__':unittest.main()
