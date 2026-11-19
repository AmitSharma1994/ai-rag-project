"""Read-only agent tools. SQL is constructed from validated fields, never model SQL."""
import json
import re
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field
from lab import calculate as safe_calculate

class Question(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=1, max_length=2000)

class Expression(BaseModel):
    model_config = ConfigDict(extra='forbid')
    expression: str = Field(min_length=1, max_length=100)

class Spend(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    department: str
    year: int = Field(ge=2020, le=2035)
    month: int = Field(ge=1, le=12)

class QueryId(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query_id: str = Field(pattern=r'^[a-zA-Z0-9-]{1,64}$')

def spend_sql(database, table, department, year, month):
    if not re.fullmatch(r'[a-z_][a-z0-9_]*', database) or not re.fullmatch(r'[a-z_][a-z0-9_]*', table):
        raise ValueError('Invalid catalog identifier.')
    args = Spend(department=department, year=year, month=month)
    if args.department not in {'engineering', 'sales', 'finance'}:
        raise ValueError('Supported departments: engineering, sales, finance.')
    return (f'SELECT department, SUM(amount_inr) AS total_inr, COUNT(*) AS expense_count '
            f'FROM "{database}"."{table}" WHERE year=\'{year}\' AND month=\'{month:02d}\' '
            f"AND department='{department}' GROUP BY department")

def build_tools(clients, settings, job_id, trace):
    athena, kb, table = clients['athena'], clients['kb'], clients['table']

    def record(name, args, result):
        # Stored only with this job, never sent to application logs.
        trace.append({'tool': name, 'arguments': args, 'result': result})
        return json.dumps(result)

    def result_for(query_id):
        job = table.get_item(Key={'job_id': job_id}, ConsistentRead=True).get('Item', {})
        if query_id not in job.get('query_ids', []):
            raise PermissionError('Query does not belong to this job.')
        query = athena.get_query_execution(QueryExecutionId=query_id)['QueryExecution']
        if query['WorkGroup'] != settings['ATHENA_WORKGROUP']:
            raise PermissionError('Unexpected Athena workgroup.')
        state = query['Status']['State']
        if state in {'FAILED', 'CANCELLED'}:
            return {'query_id': query_id, 'status': state, 'error': 'Query did not complete; inspect Athena with an authorized operator.'}
        if state != 'SUCCEEDED':
            return {'query_id': query_id, 'status': state, 'instruction': 'Use get_spend_result once more if budget allows; never invent results.'}
        data = athena.get_query_results(QueryExecutionId=query_id, MaxResults=10)['ResultSet']
        names = [column['Name'] for column in data['ResultSetMetadata']['ColumnInfo']]
        rows = data['Rows']
        if rows and [v.get('VarCharValue', '') for v in rows[0]['Data']] == names:
            rows = rows[1:]
        result = [dict(zip(names, [v.get('VarCharValue') for v in row['Data']])) for row in rows]
        return {'query_id': query_id, 'status': state, 'rows': result,
                'bytes_scanned': query.get('Statistics', {}).get('DataScannedInBytes', 0)}

    @tool(args_schema=Question)
    def search_knowledge(question: str) -> str:
        """Search fictional company policy evidence in the Bedrock Knowledge Base. Use for policy questions."""
        if not question.strip():
            raise ValueError('Blank search question.')
        response = kb.retrieve(knowledgeBaseId=settings['KNOWLEDGE_BASE_ID'], retrievalQuery={'text': question},
            retrievalConfiguration={'vectorSearchConfiguration': {'numberOfResults': 5,
                                      'overrideSearchType': settings.get('SEARCH_TYPE', 'SEMANTIC')}})
        hits = []
        for index, hit in enumerate(response.get('retrievalResults', []), 1):
            hits.append({'id': f'KB-{len(trace)+1}-{index}', 'text': hit.get('content', {}).get('text', '')[:3000],
                         'location': hit.get('location', {}), 'score': hit.get('score')})
        return record('search_knowledge', {'question': question}, {'evidence': hits})

    @tool(args_schema=Expression)
    def calculate(expression: str) -> str:
        """Evaluate arithmetic with + - * / and parentheses. No code execution."""
        return record('calculate', {'expression': expression}, {'value': safe_calculate(expression)})

    @tool(args_schema=Spend)
    def query_spend(department: str, year: int, month: int) -> str:
        """Start a read-only monthly spend aggregate for engineering, sales or finance. Returns results or a pending query ID."""
        sql = spend_sql(settings['DATABASE_NAME'], settings.get('TABLE_NAME', 'spend'), department, year, month)
        response = athena.start_query_execution(QueryString=sql,
            QueryExecutionContext={'Database': settings['DATABASE_NAME']}, WorkGroup=settings['ATHENA_WORKGROUP'])
        query_id = response['QueryExecutionId']
        table.update_item(Key={'job_id': job_id},
            UpdateExpression='SET query_ids = list_append(if_not_exists(query_ids, :empty), :query)',
            ExpressionAttributeValues={':empty': [], ':query': [query_id]})
        return record('query_spend', {'department': department, 'year': year, 'month': month}, result_for(query_id))

    @tool(args_schema=QueryId)
    def get_spend_result(query_id: str) -> str:
        """Get the status and aggregate rows of an Athena query previously started by this job."""
        return record('get_spend_result', {'query_id': query_id}, result_for(query_id))

    return [search_knowledge, calculate, query_spend, get_spend_result]
