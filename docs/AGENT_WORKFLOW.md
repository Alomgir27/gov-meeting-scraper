# Agent Workflow Documentation

## Complete Agent Workflow with Self-Healing System

```mermaid
graph TB
    Start([User Request]) --> ReadInput[Read Input Tasks JSON]
    ReadInput --> Step1[Step 1: Scrape HTML & Tree]
    Step1 --> Step1Success{Success?}
    Step1Success -->|No| Step1Retry[Retry with Error Handling]
    Step1Retry --> Step1
    Step1Success -->|Yes| Step2[Step 2: Chunk & Store]
    Step2 --> Step2Success{Success?}
    Step2Success -->|No| Step2Retry[Retry with Error Handling]
    Step2Retry --> Step2
    Step2Success -->|Yes| Step3[Step 3: Query RAG]
    Step3 --> Step3Success{Success?}
    Step3Success -->|No| Step3Retry[Retry with Error Handling]
    Step3Retry --> Step3
    Step3Success -->|Yes| Step4[Step 4: Analyze & Create Plan]
    Step4 --> Step4Success{Success?}
    Step4Success -->|No| Step4Retry[Retry with Error Handling]
    Step4Retry --> Step4
    Step4Success -->|Yes| Step5[Step 5: Execute Extraction]
    Step5 --> Step5Success{Success?}
    Step5Success -->|No| Step5SelfHeal[Self-Healing System]
    Step5SelfHeal --> Step5Retry[Retry Extraction]
    Step5Retry --> Step5Success
    Step5Success -->|Yes| SaveResults[Save Results to JSON]
    SaveResults --> End([Complete])
    
    style Start fill:#90EE90
    style End fill:#90EE90
    style Step5SelfHeal fill:#FFB6C1
```

## Step-by-Step Detailed Workflow

```mermaid
graph TB
    subgraph "Step 1: Scrape HTML & Tree Structure"
        S1Start[Start Step 1] --> S1Browser[Initialize BrowserManager]
        S1Browser --> S1Navigate[Navigate to URL]
        S1Navigate --> S1Scroll[Scroll Page to Load Content]
        S1Scroll --> S1Parse[Parse HTML with BeautifulSoup]
        S1Parse --> S1Tree[Build Tree Structure]
        S1Tree --> S1Store[Store HTML & Tree in Qdrant]
        S1Store --> S1Return[Return HTML & Tree Data]
    end
    
    subgraph "Step 2: Chunk & Store Embeddings"
        S2Start[Start Step 2] --> S2Get[Get HTML from Step 1]
        S2Get --> S2Chunk[Chunk HTML into Semantic Chunks]
        S2Chunk --> S2Embed[Generate Embeddings]
        S2Embed --> S2Store[Store Embeddings in Qdrant]
        S2Store --> S2Return[Return Chunk Count]
    end
    
    subgraph "Step 3: Query with RAG"
        S3Start[Start Step 3] --> S3Query[Generate Query Embedding]
        S3Query --> S3Search[Search Qdrant Vector DB]
        S3Search --> S3Retrieve[Retrieve Top Results]
        S3Retrieve --> S3LLM[Send to LLM with Context]
        S3LLM --> S3Answer[Return AI-Generated Answer]
    end
    
    subgraph "Step 4: Analyze & Create Extraction Plan"
        S4Start[Start Step 4] --> S4GetTree[Get Tree from Step 1]
        S4GetTree --> S4Query[Query Embeddings for Context]
        S4Query --> S4Analyze[Analyze DOM Structure with LLM]
        S4Analyze --> S4Plan[Generate Extraction Plan]
        S4Plan --> S4Save[Save Plan to JSON]
        S4Save --> S4Return[Return Plan with Selectors]
    end
    
    subgraph "Step 5: Execute Extraction with Self-Healing"
        S5Start[Start Step 5] --> S5LoadPlan[Load Plan from Step 4]
        S5LoadPlan --> S5Generate[Generate Extractor Code with AI]
        S5Generate --> S5Create[Create Extractor File]
        S5Create --> S5Syntax{Check Syntax}
        S5Syntax -->|Error| S5FixSyntax[AI Fix Syntax Errors]
        S5FixSyntax --> S5Syntax
        S5Syntax -->|OK| S5Execute[Execute Extraction]
        S5Execute --> S5Results{Results > 0?}
        S5Results -->|No| S5Debug[AI Debug & Fix]
        S5Debug --> S5Retry[Retry Extraction]
        S5Retry --> S5Results
        S5Results -->|Yes| S5Save[Save Results to JSON]
        S5Save --> S5Return[Return Results]
    end
    
    S1Return --> S2Start
    S2Return --> S3Start
    S3Return --> S4Start
    S4Return --> S5Start
```

## Self-Healing System Workflow

```mermaid
graph TB
    subgraph "Self-Healing Mechanism"
        Error[Error Detected] --> ErrorType{Error Type?}
        
        ErrorType -->|Syntax Error| SyntaxHeal[Syntax Self-Healing]
        ErrorType -->|Runtime Error| RuntimeHeal[Runtime Self-Healing]
        ErrorType -->|Zero Results| ZeroResultsHeal[Zero Results Self-Healing]
        ErrorType -->|Selector Error| SelectorHeal[Selector Self-Healing]
        
        SyntaxHeal --> SyntaxAI[AI Analyzes Syntax Error]
        SyntaxAI --> SyntaxFix[AI Generates Fix]
        SyntaxFix --> SyntaxApply[Apply Fix to Code]
        SyntaxApply --> SyntaxRetry[Retry Execution]
        
        RuntimeHeal --> RuntimeAI[AI Analyzes Runtime Error]
        RuntimeAI --> RuntimeFix[AI Generates Fix]
        RuntimeFix --> RuntimeApply[Apply Fix to Code]
        RuntimeApply --> RuntimeRetry[Retry Execution]
        
        ZeroResultsHeal --> ZeroAI[AI Debugs Extraction]
        ZeroAI --> ZeroRead[Read Extractor Code]
        ZeroRead --> ZeroCompare[Compare with Plan]
        ZeroCompare --> ZeroFix[Fix Selectors/Logic]
        ZeroFix --> ZeroRetry[Retry Extraction]
        
        SelectorHeal --> SelectorAI[AI Analyzes Selector]
        SelectorAI --> SelectorTry[Try Alternative Selectors]
        SelectorTry --> SelectorFix[Fix Container Selector]
        SelectorFix --> SelectorRetry[Retry Extraction]
        
        SyntaxRetry --> CheckSuccess{Success?}
        RuntimeRetry --> CheckSuccess
        ZeroRetry --> CheckSuccess
        SelectorRetry --> CheckSuccess
        
        CheckSuccess -->|No| MaxRetries{Max Retries?}
        MaxRetries -->|No| Error
        MaxRetries -->|Yes| Fail[Return Error]
        CheckSuccess -->|Yes| Success[Continue Workflow]
    end
    
    style Error fill:#FF6B6B
    style Success fill:#51CF66
    style Fail fill:#FF6B6B
```

## Step 5 Self-Healing Detailed Flow

```mermaid
graph TB
    subgraph "Step 5: Execute Extraction - Self-Healing Flow"
        Start[Start Step 5] --> LoadPlan[Load Plan from Step Storage]
        LoadPlan --> GenerateCode[AI Generate Extractor Code]
        GenerateCode --> CreateFile[Create Extractor File]
        CreateFile --> CheckSyntax[Check Syntax]
        
        CheckSyntax --> SyntaxOK{Syntax OK?}
        SyntaxOK -->|No| AnalyzeSyntax[AI Analyze Syntax Error]
        AnalyzeSyntax --> FixSyntax[AI Fix Syntax]
        FixSyntax --> CheckSyntax
        
        SyntaxOK -->|Yes| Execute[Execute Extraction]
        Execute --> GetResults[Get Results]
        GetResults --> HasResults{Results > 0?}
        
        HasResults -->|No| DebugZero[AI Debug Zero Results]
        DebugZero --> ReadCode[Read Extractor Code]
        ReadCode --> ComparePlan[Compare with Step 4 Plan]
        ComparePlan --> FixSelectors[Fix Selectors]
        FixSelectors --> FixLogic[Fix Extraction Logic]
        FixLogic --> Retry[Retry Extraction]
        Retry --> GetResults
        
        HasResults -->|Yes| ValidateResults[Validate Results]
        ValidateResults --> SaveResults[Save to JSON]
        SaveResults --> Complete[Complete]
        
        Execute --> RuntimeError{Runtime Error?}
        RuntimeError -->|Yes| AnalyzeError[AI Analyze Error]
        AnalyzeError --> FixError[AI Fix Error]
        FixError --> Retry
        RuntimeError -->|No| GetResults
    end
    
    style Start fill:#90EE90
    style Complete fill:#90EE90
    style DebugZero fill:#FFB6C1
    style AnalyzeError fill:#FFB6C1
```

## Tool Usage Workflow

```mermaid
graph TB
    subgraph "Tool System"
        Agent[Agent] --> ToolSelect{Select Tool}
        
        ToolSelect -->|File Ops| FileTools[File Tools]
        ToolSelect -->|Step Ops| StepTools[Step Tools]
        ToolSelect -->|Browser| BrowserTools[Browser Tools]
        ToolSelect -->|Debug| DebugTools[Debug Tools]
        
        FileTools --> CreateFile[create_file]
        FileTools --> EditFile[edit_file]
        FileTools --> ReadFile[read_file]
        FileTools --> DeleteFile[delete_file]
        FileTools --> EditSegment[edit_segment]
        
        StepTools --> Step1[step1_scrape]
        StepTools --> Step2[step2_chunk_store]
        StepTools --> Step3[step3_query]
        StepTools --> Step4[step4_analyze_extraction_plan]
        StepTools --> Step5[step5_execute_extraction]
        
        BrowserTools --> BrowserNav[browser_navigate]
        BrowserTools --> BrowserInspect[browser_inspect_element]
        BrowserTools --> BrowserScreenshot[browser_screenshot]
        
        DebugTools --> CheckSyntax[check_compiler_error]
        DebugTools --> RunPython[run_python]
        DebugTools --> Wait[wait]
        
        CreateFile --> ToolResult[Tool Result]
        EditFile --> ToolResult
        ReadFile --> ToolResult
        Step1 --> ToolResult
        Step2 --> ToolResult
        Step3 --> ToolResult
        Step4 --> ToolResult
        Step5 --> ToolResult
        BrowserNav --> ToolResult
        BrowserInspect --> ToolResult
        
        ToolResult --> AgentDecision{Success?}
        AgentDecision -->|Yes| Continue[Continue Workflow]
        AgentDecision -->|No| RetryTool[Retry or Self-Heal]
        RetryTool --> ToolSelect
    end
```

## Complete End-to-End Workflow

```mermaid
graph TB
    Start([User: Extract Meeting Data]) --> Init[Initialize Agent]
    Init --> ReadInput[Read input_tasks.json]
    ReadInput --> ParseInput[Parse URL, Dates, Goal]
    
    ParseInput --> Step1[STEP 1: Scrape]
    Step1 --> S1Browser[Open Browser with Stealth]
    S1Browser --> S1Nav[Navigate to URL]
    S1Nav --> S1Scroll[Scroll to Load Content]
    S1Scroll --> S1Parse[Parse HTML & Build Tree]
    S1Parse --> S1Store[Store in Qdrant DB]
    S1Store --> S1Check{Success?}
    S1Check -->|No| S1Heal[Self-Heal: Retry]
    S1Heal --> S1Browser
    S1Check -->|Yes| Step2[STEP 2: Chunk & Store]
    
    Step2 --> S2Get[Get HTML from Step 1]
    S2Get --> S2Chunk[Chunk HTML Semantically]
    S2Chunk --> S2Embed[Generate Embeddings]
    S2Embed --> S2Store[Store Embeddings in Qdrant]
    S2Store --> S2Check{Success?}
    S2Check -->|No| S2Heal[Self-Heal: Retry]
    S2Heal --> S2Get
    S2Check -->|Yes| Step3[STEP 3: Query RAG]
    
    Step3 --> S3Query[User Question]
    S3Query --> S3Embed[Embed Query]
    S3Embed --> S3Search[Search Qdrant]
    S3Search --> S3Retrieve[Retrieve Top Results]
    S3Retrieve --> S3LLM[LLM Generate Answer]
    S3LLM --> S3Check{Success?}
    S3Check -->|No| S3Heal[Self-Heal: Retry]
    S3Heal --> S3Query
    S3Check -->|Yes| Step4[STEP 4: Analyze Plan]
    
    Step4 --> S4GetTree[Get Tree from Step 1]
    S4GetTree --> S4Query[Query Embeddings for Context]
    S4Query --> S4Analyze[LLM Analyze DOM Structure]
    S4Analyze --> S4Plan[Generate Extraction Plan]
    S4Plan --> S4Save[Save Plan JSON]
    S4Save --> S4Check{Success?}
    S4Check -->|No| S4Heal[Self-Heal: Retry]
    S4Heal --> S4GetTree
    S4Check -->|Yes| Step5[STEP 5: Execute]
    
    Step5 --> S5LoadPlan[Load Plan from Step Storage]
    S5LoadPlan --> S5Generate[AI Generate Extractor Code]
    S5Generate --> S5Create[Create Extractor File]
    S5Create --> S5Syntax{Check Syntax}
    S5Syntax -->|Error| S5FixSyntax[AI Fix Syntax]
    S5FixSyntax --> S5Syntax
    S5Syntax -->|OK| S5Execute[Execute Extraction]
    S5Execute --> S5Results{Results > 0?}
    S5Results -->|No| S5Debug[AI Debug & Fix]
    S5Debug --> S5Fix[Fix Selectors/Logic]
    S5Fix --> S5Retry[Retry Extraction]
    S5Retry --> S5Results
    S5Results -->|Yes| S5Save[Save Results JSON]
    S5Save --> S5Check{Success?}
    S5Check -->|No| S5Heal[Self-Heal: Retry]
    S5Heal --> S5LoadPlan
    S5Check -->|Yes| Complete([Complete])
    
    style Start fill:#90EE90
    style Complete fill:#90EE90
    style S1Heal fill:#FFB6C1
    style S2Heal fill:#FFB6C1
    style S3Heal fill:#FFB6C1
    style S4Heal fill:#FFB6C1
    style S5Heal fill:#FFB6C1
    style S5FixSyntax fill:#FFB6C1
    style S5Debug fill:#FFB6C1
```

## Self-Healing Decision Tree

```mermaid
graph TB
    Error[Error Occurs] --> ErrorCategory{Categorize Error}
    
    ErrorCategory -->|Syntax Error| SyntaxFlow[Syntax Error Flow]
    ErrorCategory -->|Runtime Error| RuntimeFlow[Runtime Error Flow]
    ErrorCategory -->|Zero Results| ZeroFlow[Zero Results Flow]
    ErrorCategory -->|Timeout Error| TimeoutFlow[Timeout Error Flow]
    
    SyntaxFlow --> SyntaxAI[AI Analyzes Error]
    SyntaxAI --> SyntaxFix[Generate Fix Code]
    SyntaxFix --> SyntaxApply[Apply Fix]
    SyntaxApply --> SyntaxVerify[Verify Syntax]
    SyntaxVerify --> SyntaxRetry[Retry]
    
    RuntimeFlow --> RuntimeAI[AI Analyzes Traceback]
    RuntimeAI --> RuntimeIdentify[Identify Issue]
    RuntimeIdentify --> RuntimeFix[Generate Fix]
    RuntimeFix --> RuntimeApply[Apply Fix]
    RuntimeApply --> RuntimeRetry[Retry]
    
    ZeroFlow --> ZeroRead[Read Extractor Code]
    ZeroRead --> ZeroPlan[Compare with Plan]
    ZeroPlan --> ZeroSelectors[Check Selectors]
    ZeroSelectors --> ZeroFix[Fix Selectors]
    ZeroFix --> ZeroLogic[Fix Logic]
    ZeroLogic --> ZeroRetry[Retry]
    
    TimeoutFlow --> TimeoutWait[Increase Wait Time]
    TimeoutWait --> TimeoutRetry[Retry]
    
    SyntaxRetry --> CheckSuccess{Success?}
    RuntimeRetry --> CheckSuccess
    ZeroRetry --> CheckSuccess
    TimeoutRetry --> CheckSuccess
    
    CheckSuccess -->|Yes| Continue[Continue Workflow]
    CheckSuccess -->|No| RetryCount{Retry Count < Max?}
    RetryCount -->|Yes| Error
    RetryCount -->|No| Fail[Return Error]
    
    style Error fill:#FF6B6B
    style Continue fill:#51CF66
    style Fail fill:#FF6B6B
```

## Data Flow Diagram

```mermaid
graph LR
    subgraph "Input"
        InputJSON[input_tasks.json]
        InputJSON --> URL[URL]
        InputJSON --> Dates[Start/End Dates]
        InputJSON --> Goal[Goal]
    end
    
    subgraph "Step 1 Output"
        HTML[HTML Content]
        Tree[Tree Structure]
    end
    
    subgraph "Step 2 Output"
        Chunks[HTML Chunks]
        Embeddings[Embeddings]
    end
    
    subgraph "Step 3 Output"
        QueryResults[RAG Results]
    end
    
    subgraph "Step 4 Output"
        Plan[Extraction Plan JSON]
        Plan --> ContainerSelector[Container Selector]
        Plan --> Fields[Field Selectors]
        Plan --> Navigation[Navigation Actions]
    end
    
    subgraph "Step 5 Output"
        ExtractorCode[Extractor Python File]
        Results[Extracted Meetings JSON]
    end
    
    subgraph "Storage"
        Qdrant[(Qdrant Vector DB)]
        FileSystem[File System]
    end
    
    URL --> HTML
    URL --> Tree
    HTML --> Chunks
    HTML --> Embeddings
    Tree --> Qdrant
    Chunks --> Qdrant
    Embeddings --> Qdrant
    Qdrant --> QueryResults
    Tree --> Plan
    QueryResults --> Plan
    Plan --> FileSystem
    Plan --> ExtractorCode
    ExtractorCode --> Results
    Results --> FileSystem
    
    style Qdrant fill:#FFD700
    style FileSystem fill:#87CEEB
```

## Agent Decision Flow

```mermaid
graph TB
    Agent[Agent Receives Request] --> Parse[Parse Request]
    Parse --> Identify{Identify Task Type}
    
    Identify -->|Extract Meetings| ExtractFlow[Extraction Flow]
    Identify -->|Query Data| QueryFlow[Query Flow]
    Identify -->|Debug| DebugFlow[Debug Flow]
    Identify -->|Other| OtherFlow[Other Flow]
    
    ExtractFlow --> CheckStep1{Step 1 Done?}
    CheckStep1 -->|No| DoStep1[Execute Step 1]
    CheckStep1 -->|Yes| CheckStep2{Step 2 Done?}
    CheckStep2 -->|No| DoStep2[Execute Step 2]
    CheckStep2 -->|Yes| CheckStep4{Step 4 Done?}
    CheckStep4 -->|No| DoStep4[Execute Step 4]
    CheckStep4 -->|Yes| CheckStep5{Step 5 Done?}
    CheckStep5 -->|No| DoStep5[Execute Step 5]
    CheckStep5 -->|Yes| Complete[Complete]
    
    QueryFlow --> DoStep3[Execute Step 3]
    DoStep3 --> ReturnResults[Return Results]
    
    DebugFlow --> UseBrowser[Use Browser Tools]
    UseBrowser --> Inspect[Inspect Elements]
    Inspect --> Fix[Fix Issues]
    Fix --> Retry[Retry]
    
    DoStep1 --> CheckSuccess1{Success?}
    DoStep2 --> CheckSuccess2{Success?}
    DoStep4 --> CheckSuccess4{Success?}
    DoStep5 --> CheckSuccess5{Success?}
    
    CheckSuccess1 -->|No| SelfHeal1[Self-Heal Step 1]
    CheckSuccess2 -->|No| SelfHeal2[Self-Heal Step 2]
    CheckSuccess4 -->|No| SelfHeal4[Self-Heal Step 4]
    CheckSuccess5 -->|No| SelfHeal5[Self-Heal Step 5]
    
    SelfHeal1 --> DoStep1
    SelfHeal2 --> DoStep2
    SelfHeal4 --> DoStep4
    SelfHeal5 --> DoStep5
    
    style Agent fill:#90EE90
    style Complete fill:#90EE90
    style SelfHeal1 fill:#FFB6C1
    style SelfHeal2 fill:#FFB6C1
    style SelfHeal4 fill:#FFB6C1
    style SelfHeal5 fill:#FFB6C1
```

## Key Features

### Self-Healing System
- **Automatic Error Detection**: Detects syntax errors, runtime errors, zero results, and selector issues
- **AI-Powered Fixes**: Uses LLM to analyze errors and generate fixes
- **Retry Mechanism**: Automatically retries with fixes applied
- **Max Retries**: Prevents infinite loops with configurable retry limits

### Step Workflow
1. **Step 1**: Scrapes HTML and builds tree structure, stores in Qdrant
2. **Step 2**: Chunks HTML and generates embeddings, stores in Qdrant
3. **Step 3**: Queries stored data using RAG for answers
4. **Step 4**: Analyzes DOM structure and creates extraction plan with selectors
5. **Step 5**: Generates extractor code, executes extraction with self-healing

### Tool System
- **File Tools**: Create, edit, read, delete files
- **Step Tools**: Execute workflow steps
- **Browser Tools**: Navigate, inspect, screenshot
- **Debug Tools**: Check syntax, run Python, wait

### Data Storage
- **Qdrant Vector DB**: Stores HTML, tree nodes, and embeddings
- **File System**: Stores extraction plans and results as JSON files
- **Step Storage**: Tracks workflow progress and step outputs

