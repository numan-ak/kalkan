# References

Numbered as in the R2 report. Each entry notes where the project uses it.

| # | Reference | Used for |
|---|---|---|
| 1 | Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., Cao, Y. *ReAct: Synergizing Reasoning and Acting in Language Models.* ICLR 2023. | Tool-using agent loop |
| 2 | Model Context Protocol. *Specification.* https://modelcontextprotocol.io/specification (accessed 22.10.2026). | Protocol the gateway implements |
| 3 | Hou, X., Zhao, Y., Wang, S., Wang, H. *Model Context Protocol (MCP): Landscape, Security Threats, and Future Research Directions.* arXiv:2503.23278, 2025. | MCP threat landscape |
| 4 | Radosevich, B., Halloran, J. T. *MCP Safety Audit: LLMs with the Model Context Protocol Allow Major Security Exploits.* arXiv:2504.03767, 2025. | Concrete MCP exploits |
| 5 | Greshake, K., Abdelnabi, S., Mishra, S., Endres, C., Holz, T., Fritz, M. *Not What You've Signed Up For.* Proc. 16th ACM AISec Workshop, 2023. | Indirect prompt injection |
| 6 | OWASP Foundation. *OWASP Top 10 for LLM Applications 2025.* https://genai.owasp.org/llm-top-10/ (accessed 22.10.2026). | Threat mapping |
| 7 | Sandhu, R. S., Coyne, E. J., Feinstein, H. L., Youman, C. E. *Role-Based Access Control Models.* IEEE Computer 29(2):38–47, 1996. | RBAC model |
| 8 | Rose, S., Borchert, O., Mitchell, S., Connelly, S. *Zero Trust Architecture.* NIST SP 800-207, 2020. | Zero-trust design principle |
| 9 | Liu, F. T., Ting, K. M., Zhou, Z.-H. *Isolation Forest.* Proc. IEEE ICDM 2008, pp. 413–422. | Anomaly model 1 |
| 10 | Du, M., Li, F., Zheng, G., Srikumar, V. *DeepLog: Anomaly Detection and Diagnosis from System Logs through Deep Learning.* Proc. ACM CCS 2017, pp. 1285–1298. | Anomaly model 2 (sequence) |
| 11 | Debenedetti, E., Zhang, J., Balunović, M., Beurer-Kellner, L., Fischer, M., Tramèr, F. *AgentDojo.* NeurIPS Datasets and Benchmarks, 2024. | Agent attack evaluation |
| 12 | Zhan, Q., Liang, Z., Ying, Z., Kang, D. *InjecAgent.* Findings of ACL 2024, pp. 10471–10506. | Tool-agent attack categories |
| 13 | Jones, M., Bradley, J., Sakimura, N. *JSON Web Token (JWT).* RFC 7519, IETF, 2015. | Agent / user tokens |
| 14 | Hardt, D. (ed.). *The OAuth 2.0 Authorization Framework.* RFC 6749, IETF, 2012. | Delegated authorisation; MCP auth builds on OAuth |
| 15 | Shostack, A. *Threat Modeling: Designing for Security.* Wiley, 2014. | STRIDE method |
| 16 | OWASP Foundation. *Application Security Verification Standard (ASVS) 5.0.* 2025. https://owasp.org/www-project-application-security-verification-standard/ | Security requirements and penetration-test checklist |
| 17 | Hochreiter, S., Schmidhuber, J. *Long Short-Term Memory.* Neural Computation 9(8):1735–1780, 1997. | LSTM model |
| 18 | Chandola, V., Banerjee, A., Kumar, V. *Anomaly Detection: A Survey.* ACM Computing Surveys 41(3), Article 15, 2009. | Anomaly detection background |
| 19 | Belmont, R. *Salesforce Hosted MCP Servers Are Now Generally Available.* Salesforce Developers Blog, 29.04.2026. https://developer.salesforce.com/blogs/2026/04/salesforce-hosted-mcp-servers-are-now-generally-available (accessed 14.11.2026). | Vendor MCP servers run as the authenticated user and recommend an MCP gateway for central governance across vendors — the role of this project (D-003) |
