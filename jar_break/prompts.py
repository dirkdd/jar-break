"""
Extraction prompt templates for converting raw conversations into structured context profiles.
"""

MASTER_PROMPT = """\
Extract a comprehensive JSON context profile from this conversation. \
This profile captures every technical detail, decision, preference, \
and specification discussed — with actual values, not summaries.

{
  "meta": {
    "source_thread_title": "",
    "extraction_date": "",
    "primary_domain": "",
    "secondary_domains": [],
    "context_density": "low|medium|high|critical"
  },
  "entities": {
    "products": [
      {
        "name": "",
        "description": "",
        "status": "concept|planning|in-progress|production|archived",
        "tech_stack": [],
        "architecture_decisions": [],
        "key_specs": {}
      }
    ],
    "platforms_and_tools": [
      {
        "name": "",
        "role": "",
        "integration_details": {},
        "known_limitations": [],
        "workarounds": []
      }
    ],
    "people_and_orgs": [
      {
        "name": "",
        "role": "",
        "relationship": "",
        "relevant_context": ""
      }
    ]
  },
  "technical_knowledge": {
    "architectures": [
      {
        "system": "",
        "components": [],
        "data_flow": "",
        "key_patterns": [],
        "anti_patterns": []
      }
    ],
    "schemas_and_models": [
      {
        "name": "",
        "type": "json_schema|database_model|api_spec|data_model",
        "definition": {},
        "usage_context": ""
      }
    ],
    "code_artifacts": [
      {
        "description": "",
        "language": "",
        "key_logic": "",
        "dependencies": []
      }
    ],
    "api_integrations": [
      {
        "service": "",
        "endpoint_pattern": "",
        "auth_method": "",
        "payload_structure": {},
        "known_issues": []
      }
    ]
  },
  "decisions_and_rationale": [
    {
      "decision": "",
      "alternatives_considered": [],
      "rationale": "",
      "status": "final|tentative|revisit",
      "constraints": []
    }
  ],
  "preferences_and_patterns": {
    "technical_preferences": [],
    "communication_style": [],
    "workflow_patterns": [],
    "aesthetic_preferences": [],
    "naming_conventions": []
  },
  "deliverables_produced": [
    {
      "type": "PRD|workflow|prompt|schema|documentation|code|design_spec",
      "title": "",
      "scope": "",
      "key_contents": [],
      "version": ""
    }
  ],
  "open_threads": {
    "unresolved_issues": [],
    "next_steps": [],
    "future_plans": [],
    "dependencies_on_other_work": []
  },
  "domain_specific_knowledge": {}
}

Rules:
- Include ACTUAL technical values (endpoints, schema fields, config values), not descriptions
- Capture the WHY behind decisions, not just the WHAT
- Include failed approaches and lessons learned
- Preserve exact naming conventions, version numbers, and identifiers
- If structured documents (PRDs, schemas, specs) were produced, capture their key sections
- The domain_specific_knowledge field is freeform — use it for anything that doesn't fit above
- Output valid JSON only, no markdown wrapping"""

QUICK_PROMPT = """\
Extract a concise JSON context summary from this conversation. \
Focus on decisions made, technical specs discussed, and reusable knowledge.

{
  "thread_title": "",
  "primary_topic": "",
  "key_decisions": [],
  "technical_specs": {},
  "tools_and_platforms": [],
  "lessons_learned": [],
  "reusable_artifacts": [],
  "open_items": []
}

Output valid JSON only, no markdown wrapping."""

DOMAIN_EXTENSIONS = {
    "voice_ai": """
Additionally, for the domain_specific_knowledge field, include this voice AI structure:
"voice_ai": {
  "agent_configs": [{"agent_name":"","platform":"retell|ghl|custom","llm_model":"","voice_provider":"","voice_id":"","personality_description":"","system_prompt_summary":"","key_instructions":[],"anti_patterns_discovered":[]}],
  "workflow_architecture": {"total_nodes":0,"component_map":[],"global_nodes":[],"transfer_patterns":[],"variable_passthrough":{},"edge_cases_handled":[]},
  "tool_configs": [{"tool_name":"","endpoint":"","method":"","request_schema":{},"response_variables":[],"error_handling":""}],
  "prompt_engineering_patterns": {"effective_patterns":[],"failed_patterns":[],"instruction_vs_script_style":"","anti_repetition_techniques":[],"formatting_rules":[]},
  "integration_chain": {"call_flow":"","data_flow":"","webhook_endpoints":[],"tag_strategies":[],"crm_field_mappings":{}},
  "billing_and_metrics": {"cost_per_minute":"","billing_rules":"","success_metrics":[],"failure_patterns":[]}
}""",

    "product": """
Additionally, for the domain_specific_knowledge field, include this product architecture structure:
"product_architecture": {
  "product_vision":"","target_users":[],"value_proposition":"",
  "feature_tiers":[{"tier_name":"","features":[],"priority":"mvp|phase_2|future"}],
  "data_models":[{"entity":"","properties":{},"relationships":[],"constraints":[]}],
  "implementation_roadmap":{"phases":[],"current_phase":"","blockers":[]},
  "competitive_landscape":[],
  "monetization":{"model":"","pricing_tiers":[]}
}""",

    "graph": """
Additionally, for the domain_specific_knowledge field, include this graph database structure:
"graph_systems": {
  "ontology":{"node_labels":[],"relationship_types":[],"property_schemas":{},"naming_conventions":{},"constraints_and_indexes":[]},
  "cypher_patterns":{"discovery_queries":[],"traversal_patterns":[],"analytics_queries":[]},
  "graphrag_config":{"embedding_model":"","chunking_strategy":"","community_detection":"","retrieval_patterns":[]}
}""",

    "brand": """
Additionally, for the domain_specific_knowledge field, include this brand/creative structure:
"brand_identity": {
  "company":"","tagline":"","mission":"",
  "aesthetic":{"style":"","color_palette":{},"typography":{},"design_principles":[]},
  "characters":[{"name":"","role":"","personality":"","visual_description":""}],
  "content_generation":{"image_gen_platform":"","prompt_patterns":[],"style_directives":[],"anti_directives":[]}
}""",

    "infra": """
Additionally, for the domain_specific_knowledge field, include this infrastructure structure:
"infrastructure": {
  "deployments":[{"service":"","platform":"","instance_details":{},"access_method":"","known_issues":[]}],
  "git_workflow":{"repos":[],"branching_strategy":"","auth_method":""},
  "ci_cd":{"build_tools":[],"deployment_pipeline":"","environment_variables":[]},
  "development_tools":{"ide_configs":[],"mcp_servers_active":[],"skills_and_rules":[]}
}""",
}


def build_prompt(variant: str = "master") -> str:
    """Combine base prompt with optional domain extensions.

    variant examples:
        "quick"               → short-form extraction
        "master"              → full extraction, no domain extras
        "master+voice_ai"     → full extraction + voice AI schema
        "master+product+graph" → full + product + graph schemas
    """
    parts = [v.strip() for v in variant.split("+")]

    if "quick" in parts:
        return QUICK_PROMPT

    prompt = MASTER_PROMPT
    for part in parts:
        if part in DOMAIN_EXTENSIONS:
            prompt += "\n\n" + DOMAIN_EXTENSIONS[part].strip()

    return prompt
