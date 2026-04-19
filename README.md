# Personalized Discord News Bot

An AI Discord bot built with Modal (serverless platform) and [Safron API](https://docs.safron.io/) that provides personalized synthesized news reports for tech using social listening APIs and AI/LLM services.

The bot processes thousands of posts and comments from tech websites (Reddit, HN, Github, tech blogs, X, ArXiv) by preprocessing and caching data then through various prompt-chaining strategies produces an extensive report that should be interesting to a user based on their profile. 


![Discord Bot Example](images/example_discord.png)

Everything is citated back to exact sources so the user can vet the information.


## Tools used
1. **[Modal](https://modal.com/)**: for hosting, set with min_container=1 to prevent timeouts.
2. **[Discord](https://discord.com/)**: to run the bot through, setting up two commands (/setup and /news) user can run.
3. **[Safron](https://docs.safron.io/)**: for structured data on the tech scene, using the keywords and ai-facts endpoints to gather data.
4. **[MongoDB](https://www.mongodb.com/)**: to store user profiles so it's easy for users to run /news without having to repeat themselves.
5. **LLMs**: [Gemini](https://ai.google.dev/) and [OpenAI GPT](https://platform.openai.com) is used to transform natural language into json inputs along with GPT-5 at the end that find themes and summarizes.

