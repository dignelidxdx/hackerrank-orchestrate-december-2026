class CampaignController:
    """Presentation controller delegates execution to the injected run use case."""
    def __init__(self,run_service):self.run_service=run_service
    def run(self):return self.run_service.execute()
